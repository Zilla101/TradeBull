from compare import *
# Exclude Aug 30 and 31 on both sides and reserve final 15 minutes before gap.
original=p.candidates
def clean(tag):
 x=original(tag)
 if tag=='prior08':
  for key in x:x[key]=[r for r in x[key] if r['start']<1756512000000-900000]
 return x
if __name__=='__main__':
 p.candidates=clean
 p.root=prior.root
 prior.summarize(sys.argv[1:],'cut')
 report(sys.argv[1:],'cut')

