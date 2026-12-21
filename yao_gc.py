"""Educational Yao GC + DH 1-out-of-2 OT; semi-honest, not production crypto."""
import argparse
import json
import multiprocessing as mp
import random
import secrets
import time
from dataclasses import dataclass
from hashlib import sha256
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

# RFC 3526 section 3, safe-prime group 14. g=2 has order q=(p-1)/2.
P = int("""FFFFFFFF FFFFFFFF C90FDAA2 2168C234 C4C6628B 80DC1CD1
29024E08 8A67CC74 020BBEA6 3B139B22 514A0879 8E3404DD
EF9519B3 CD3A431B 302B0A6D F25F1437 4FE1356D 6D51C245
E485B576 625E7EC6 F44C42E9 A637ED6B 0BFF5CB6 F406B7ED
EE386BFB 5A899FA5 AE9F2411 7C4B1FE6 49286651 ECE45B3D
C2007CB8 A163BF05 98DA4836 1C55D39A 69163FA8 FD24CF5F
83655D23 DCA3AD96 1C62F356 208552BB 9ED52907 7096966D
670C354E 4ABC9804 F1746C08 CA18217C 32905E46 2E36CE3B
E39E772C 180E8603 9B2783A2 EC07A28F B5C55DF0 6F4C52C9
DE2BCBF6 95581718 3995497C EA956AE5 15D22618 98FA0510
15728E5A 8AACAA68 FFFFFFFF FFFFFFFF""".replace(" ", "").replace("\n", ""), 16)
Q = (P-1)//2
G = 2
LABEL_BYTES = 16

def exp():
    return secrets.randbelow((1 << 256)-1)+1

def valid_group(z):
    if not 1 < z < P-1 or pow(z,Q,P) != 1:
        raise ValueError("Invalid DH group element")

def ot_key(shared, session, index, branch):
    return sha256(b"OT-v1" + session + index.to_bytes(4,"big") + bytes([branch])
                  + shared.to_bytes(256,"big")).digest()

def seal(key, msg, aad):
    nonce = secrets.token_bytes(12)
    return (nonce + AESGCM(key).encrypt(nonce,msg,aad)).hex()

def open_row(key, ciphertext, aad):
    raw = bytes.fromhex(ciphertext)
    return AESGCM(key).decrypt(raw[:12],raw[12:],aad)

def ot_offer():
    a = exp()
    return a, pow(G,a,P)

def ot_select(A, choice):
    valid_group(A)
    if choice not in (0,1):
        raise ValueError("choice must be bit")
    while True:
        b=exp()
        B=pow(G,b,P)* (A if choice else 1) % P
        if B not in (1,A):
            return b,B

def ot_reply(a,A,B,pair,session,index):
    valid_group(B)
    if B == A:
        raise ValueError("degenerate OT")
    shared0=pow(B,a,P)
    shared1=pow(B*pow(A,-1,P)%P,a,P)
    return [seal(ot_key(s,session,index,j),pair[j],b"OT-label")
            for j,s in enumerate((shared0,shared1))]

def ot_receive(A,b,choice,pair,session,index):
    return open_row(ot_key(pow(A,b,P),session,index,choice),pair[choice],b"OT-label")

@dataclass(frozen=True)
class Gate:
    op: str
    left: int
    right: int
    out: int

def comparator(n):
    """LSB->MSB recurrence: c'= (a AND (a XOR b)) OR ((NOT(a XOR b)) AND c)."""
    if not 1 <= n <= 256:
        raise ValueError("bits must be 1..256")
    gates=[]
    zero,one=2*n,2*n+1
    def emit(op,l,r):
        out=2*n+2+len(gates)
        gates.append(Gate(op,l,r,out))
        return out
    c=zero
    for i in range(n):
        d=emit("XOR",i,n+i)
        hi=emit("AND",i,d)
        equal=emit("XOR",d,one)
        lo=emit("AND",equal,c)
        c=emit("OR",hi,lo)
    return gates,c

def truth(op,a,b):
    return {"AND":a&b,"OR":a|b,"XOR":a^b}[op]

def gate_key(a,b,session,idx):
    return sha256(b"GC-v1"+session+idx.to_bytes(4,"big")+a+b).digest()

def garble(n,session):
    gates,out=comparator(n)
    labels=[(secrets.token_bytes(LABEL_BYTES),secrets.token_bytes(LABEL_BYTES))
            for _ in range(out+1)]
    tables=[]
    for idx,g in enumerate(gates):
        rows=[seal(gate_key(labels[g.left][a],labels[g.right][b],session,idx),
                   labels[g.out][truth(g.op,a,b)],b"GC-row")
              for a in (0,1) for b in (0,1)]
        secrets.SystemRandom().shuffle(rows)
        tables.append(rows)
    return labels,tables,out

def evaluate(n,session,tables,known):
    gates,out=comparator(n)
    if len(tables)!=len(gates):
        raise ValueError("wrong gate count")
    known=dict(known)
    for idx,g in enumerate(gates):
        key=gate_key(known[g.left],known[g.right],session,idx)
        # Baseline: no point-and-permute; try shuffled rows until authenticated.
        for row in tables[idx]:
            try:
                known[g.out]=open_row(key,row,b"GC-row")
                break
            except InvalidTag:
                continue
        else:
            raise ValueError("No valid garbled row")
    return known[out]

def bits(x,n):
    if not 0 <= x < 1<<n:
        raise ValueError("input outside unsigned bit width")
    return [(x>>i)&1 for i in range(n)]

class Channel:
    """Serialize protocol messages; count JSON byte payload, excluding pipe framing."""
    def __init__(self,conn):
        self.conn=conn
        self.sent=0
    def send(self,obj):
        raw=json.dumps(obj,separators=(",",":")).encode()
        self.conn.send_bytes(raw)
        self.sent+=len(raw)
    def recv(self):
        if not self.conn.poll(120):
            raise TimeoutError("Peer did not send message")
        return json.loads(self.conn.recv_bytes())

def alice(conn,x,n,queue):
    ch=Channel(conn)
    start=time.perf_counter()
    try:
        session=secrets.token_bytes(16)
        t=time.perf_counter()
        labels,tables,out=garble(n,session)
        garble_ms=(time.perf_counter()-t)*1000
        own=[labels[i][v].hex() for i,v in enumerate(bits(x,n))]
        ch.send({"session":session.hex(),"tables":tables,"alice":own,
                 "constants":[labels[2*n][0].hex(),labels[2*n+1][1].hex()]})
        t=time.perf_counter()
        offers=[ot_offer() for _ in range(n)]
        ch.send([hex(A) for a,A in offers])
        Bs=ch.recv()
        if len(Bs)!=n: raise ValueError("wrong OT count")
        ch.send([ot_reply(a,A,int(B,16),labels[n+i],session,i)
                 for i,((a,A),B) in enumerate(zip(offers,Bs))])
        ot_ms=(time.perf_counter()-t)*1000
        output=bytes.fromhex(ch.recv()["output"])
        if output not in labels[out]: raise ValueError("invalid output label")
        result=int(output==labels[out][1])
        ch.send({"result":result})
        queue.put(("alice",{"result":result,"garble_ms":garble_ms,"alice_ot_ms":ot_ms,
                            "alice_sent_bytes":ch.sent,"alice_ms":(time.perf_counter()-start)*1000}))
    except Exception as e:
        queue.put(("error",f"Alice: {e!r}"))
        raise
    finally:
        conn.close()

def bob(conn,y,n,queue):
    ch=Channel(conn)
    start=time.perf_counter()
    try:
        payload=ch.recv()
        session=bytes.fromhex(payload["session"])
        As=ch.recv()
        if len(As)!=n: raise ValueError("wrong OT count")
        As=[int(A,16) for A in As]
        choices=bits(y,n)
        t=time.perf_counter()
        selects=[ot_select(A,c) for A,c in zip(As,choices)]
        ch.send([hex(B) for b,B in selects])
        pairs=ch.recv()
        if len(pairs)!=n: raise ValueError("wrong OT ciphertext count")
        received=[ot_receive(A,b,c,pair,session,i)
                  for i,(A,(b,B),c,pair) in enumerate(zip(As,selects,choices,pairs))]
        ot_ms=(time.perf_counter()-t)*1000
        known={i:bytes.fromhex(v) for i,v in enumerate(payload["alice"])}
        known.update({n+i:v for i,v in enumerate(received)})
        known.update({2*n+i:bytes.fromhex(v) for i,v in enumerate(payload["constants"])})
        t=time.perf_counter()
        output=evaluate(n,session,payload["tables"],known)
        eval_ms=(time.perf_counter()-t)*1000
        ch.send({"output":output.hex()})
        result=ch.recv()["result"]
        queue.put(("bob",{"result":result,"eval_ms":eval_ms,"bob_ot_ms":ot_ms,
                          "bob_sent_bytes":ch.sent,"bob_ms":(time.perf_counter()-start)*1000}))
    except Exception as e:
        queue.put(("error",f"Bob: {e!r}"))
        raise
    finally:
        conn.close()

def run(x,y,n):
    """Two spawned processes; parent supplies synthetic inputs and checks output."""
    comparator(n)
    bits(x,n); bits(y,n)
    ctx=mp.get_context("spawn")
    a,b=ctx.Pipe()
    queue=ctx.Queue()
    pa=ctx.Process(target=alice,args=(a,x,n,queue))
    pb=ctx.Process(target=bob,args=(b,y,n,queue))
    start=time.perf_counter()
    pa.start(); pb.start(); a.close(); b.close()
    try:
        messages=dict(queue.get(timeout=180) for _ in range(2))
        if "error" in messages: raise RuntimeError(messages["error"])
        pa.join(5); pb.join(5)
        if pa.exitcode!=0 or pb.exitcode!=0:
            raise RuntimeError("party failed")
        A,B=messages["alice"],messages["bob"]
        if A["result"]!=B["result"]: raise ValueError("inconsistent outputs")
        result={**A,**B,"bits":n,"gates":5*n,"ot_count":n,
                "payload_bytes":A["alice_sent_bytes"]+B["bob_sent_bytes"],
                "wall_ms":(time.perf_counter()-start)*1000}
        return result
    finally:
        for p in (pa,pb):
            if p.is_alive(): p.terminate()
            p.join()
        queue.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description="Yao GC secure unsigned comparison x > y")
    p.add_argument("--alice",type=int,required=True)
    p.add_argument("--bob",type=int,required=True)
    p.add_argument("--bits",type=int,default=8)
    args=p.parse_args()
    result=run(args.alice,args.bob,args.bits)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    assert result["result"]==int(args.alice>args.bob)
