# Example: Cipher Feasibility Gate & Initialism Bayes Factor

Test a short cryptogram (below Shannon unicity) and a Somerton-Man-style uppercase string before running any solver:

```bash
uncover gate cipher \
  --input examples/cipher_unicity/z13_sample.txt \
  --cipher-model homophonic \
  --alphabet-size 26

uncover decipher initialism-bayes \
  --text "WRGOABABDMLIAOIWTBIMPANETPMLIABOAIAQCITTMTSAMSTGAB"
```
