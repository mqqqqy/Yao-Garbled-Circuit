import secrets
import unittest
from cryptography.exceptions import InvalidTag
from yao_gc import *

class TestYao(unittest.TestCase):
    def test_ot_both_choices(self):
        for choice in (0,1):
            pair=(secrets.token_bytes(16),secrets.token_bytes(16))
            session=secrets.token_bytes(16)
            a,A=ot_offer()
            b,B=ot_select(A,choice)
            reply=ot_reply(a,A,B,pair,session,0)
            self.assertEqual(ot_receive(A,b,choice,reply,session,0),pair[choice])
            # Receiver's derived secret cannot authenticate the other ciphertext.
            with self.assertRaises(InvalidTag):
                open_row(ot_key(pow(A,b,P),session,0,1-choice),reply[1-choice],b"OT-label")

    def test_all_3bit_gc(self):
        # Circuit-only validation, fresh labels each input pair; not an OT test.
        for x in range(8):
            for y in range(8):
                n=3; session=secrets.token_bytes(16)
                labels,tables,out=garble(n,session)
                known={i:labels[i][v] for i,v in enumerate(bits(x,n)+bits(y,n))}
                known.update({2*n:labels[2*n][0],2*n+1:labels[2*n+1][1]})
                self.assertEqual(evaluate(n,session,tables,known),labels[out][int(x>y)])

    def test_end_to_end(self):
        for x,y in [(0,0),(0,15),(15,0),(7,7),(8,7),(7,8)]:
            result=run(x,y,4)
            self.assertEqual(result["result"],int(x>y))
            self.assertEqual(result["ot_count"],4)

    def test_invalid(self):
        with self.assertRaises(ValueError): bits(8,3)
        with self.assertRaises(ValueError): valid_group(1)
        with self.assertRaises(ValueError): comparator(0)

if __name__=="__main__":
    unittest.main()
