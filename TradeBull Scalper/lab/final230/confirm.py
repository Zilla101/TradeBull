"""Report new windows independently, plus all windows with no duplicates."""
import diagnose as d, attribution as a
from portfolio import candidates,root,output
import csv
extra=['public02','public05','public07']
if __name__=='__main__':
 for tag in extra:
  for s in ('BTCUSDm','XAUUSDm'):
   assert (root/f'{s}-{tag}.json').exists()
 for prefix,tags in [('confirm_',extra),('all_',sorted(d.tags+extra))]:
  def emit(file,*args):output(prefix+file,*args)
  d.output=a.output=emit
  groups={t:candidates(t) for t in tags}
  d.summarize(groups)
  if prefix=='confirm_':
   a.tags=tags
   a.run()
   d.horizon(groups)
  for row in csv.DictReader((root/(prefix+'pooled.csv')).open()):
   if row['scope']=='pair' or row['version']=='230':print(prefix,row['version'],row['scope'],row['trades'],row['net'],row['closedDD'])

