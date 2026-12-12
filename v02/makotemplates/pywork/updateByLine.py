"""updateByLine.py  Begun Apr 10, 2014
 This program is intended to be rather general.
 The 'changein' file consists of a sequence of line pairs:
 nn old old-text
 nn new new-text
 nn is the line number (starting at 1) in the input vcp file.
 'old' and 'new' are fixed.
 old-text should be identical to the text of line nn in input vcp file.
 new-text is the replacement for line nn, written to the output vcp file.
 'changein' file should be utf-8 encoded.
 Nov 16, 2014 comment line
 May 30, 2017.  Allow for 'ins' (insert) and 'del' (delete) in addition to 'new'
   1234 old xyz
   1234 ins uvw
   1234 old xyz
   1234 del 
 NOTE: This introduces complications regarding line numbers.
  The interpretation is that 
  (a) the line number (1234) represents the line number in the INPUT file
  (b) For 'ins', the inserted line ('uvw') is inserted AFTER this line
  (c) For 'del', the text part is ignored (should typically be blank,
      and there should be a space character after 'del': '1234 del '
 Nov 27, 2018. Changed print X to print(X), for python3 compatibility.
"""
#
from __future__ import print_function

import re
import sys


class Change(object):
 def __init__(self,n,oldline,newline):
  self.n = n
  m = re.search(r'^([0-9]+) old (.*)$',oldline)
  m1 = re.search(r'^([0-9]+) (new|ins|del) (.*)$',newline)
  if (not m) or (not m1):
   print('Change error(1) @ line %s:' % n)
   out= 'oldline=%s' % oldline
   print(out)
   out= 'newline=%s' % newline
   print(out)
   exit(1)
  self.chgcode = m1.group(2)
  nold = m.group(1)
  m = re.search(r'^([0-9]+) old (.*)$',oldline)
  oldtext = m.group(2)
  nnew = m1.group(1)
  newtext = m1.group(3)
  if nold != nnew:
   print('Change error(2) @ line %s:' % n)
   print('nold(%s) != nnew(%s)' % (nold,nnew))
   out= 'oldline=%s' % oldline
   print(out)
   out= 'newline=%s' % newline
   print(out)
   exit(1)   
  if (not m) or (not m1):
   print('Change error(2) @ line %s:' % n)
   out= 'oldline=%s' % oldline
   print(out)
   out= 'newline=%s' % newline
   print(out)
   exit(1)
  self.lnumstr = nold # same as nnew
  self.oldtext = oldtext
  self.newtext = newtext

def init_changein(changein ):
 changes = [] # ret
 f = open(changein, encoding='utf-8')
 n = 0
 for line in f:
  line = line.rstrip('\r\n')
  if line.startswith(';'):  # skip comment line
   continue
  n = n + 1
  if (n % 2) == 1:
   oldline = line
  else:
   newline = line
   chgrec = Change(n-1,oldline,newline)
   changes.append(chgrec)
 f.close()
 if (n % 2) != 0:
  print("ERROR init_changein: Expected EVEN number of lines in",changein)
  exit(1)
 return changes
def _split_ending(line):
 """Split one physical line into (text, terminator) without normalising."""
 if line.endswith('\r\n'):
  return line[:-2], '\r\n'
 if line.endswith('\n'):
  return line[:-1], '\n'
 if line.endswith('\r'):
  return line[:-1], '\r'
 return line, ''


def _dominant_ending(endings):
 """Most common non-empty terminator (first seen wins ties; '\\n' if none)."""
 counts = {}
 order = []
 for rec_endings in endings:
  for ending in rec_endings:
   if not ending:
    continue
   if ending not in counts:
    order.append(ending)
   counts[ending] = counts.get(ending, 0) + 1
 if not counts:
  return '\n'
 return max(order, key=counts.__getitem__)


def update(filein,changein,fileout):
 # determine change structure from changein file
 changes = init_changein(changein)
 # initialize input records. newline='' keeps every record's exact
 # terminator: CDSL sources are byte-sensitive (CRLF and BOM must survive),
 # and text-mode translation used to rewrite every untouched line
 # (LF -> CRLF on Windows, CRLF -> LF elsewhere).
 recs = []
 endings = []
 with open(filein, encoding='utf-8', newline='') as f:
  for line in f:
   text, ending = _split_ending(line)
   recs.append([text])
   endings.append([ending])
 default_ending = _dominant_ending(endings)
 print(len(recs),"lines read from",filein)
 # process change records
 # counter for each type ('new','ins','del') of change record
 counter = {}
 for change in changes:
  lnum = int(change.lnumstr)
  # line numbers start at 1 (see module docstring). Refuse 0/negatives
  # explicitly: recs[-1] would otherwise silently wrap to the LAST record
  # and edit the wrong line with exit 0 (bughunt 08.12.2026, HIGH-1).
  if lnum < 1:
   print("lnum error: ",change.lnumstr)
   exit(1)
  irec = lnum - 1 # since lnum assumed to start at 1
  try:
   oldrec = recs[irec]
  except Exception:
   print("lnum error: ",change.lnumstr)
   exit(1)
  oldend = endings[irec]
  # oldrec is a list of lines, typically with just 1 line.
  # We assume there is always at least 1 element in this tuple, and
  # that it's text matches the 'oldtext' of the change
  if len(oldrec)==0:
   print("update ERROR #1. record has been deleted for linenum=",lnum)
   exit(1)
  oldtext = oldrec[0]
  if oldtext != change.oldtext:
   print("CHANGE ERROR #2: Old mismatch line %s of %s" %(change.n,changein))
   print("Change record lnum =",lnum)
   out = "Change old text:\n%s" % change.oldtext
   print(out)
   out = "Change old input:\n%s" % oldtext
   print(out)
   out = "line from %s:" % filein
   print(out)
   exit(1)
  code = change.chgcode
  # update counter
  if code not in counter:
   counter[code] = 0
  counter[code] = counter[code] + 1
  if code == 'new':  
   # a simple change. Make this to the last in list of oldrecs
   end = oldend.pop()  # keep the terminator of the replaced line
   oldrec.pop()  # remove last record
   oldrec.append(change.newtext)  # insert new text at end
   oldend.append(end)
   recs[irec] = oldrec
  elif code == 'ins':
   # insert new text onto end of oldrec
   anchor_ending = oldend[-1]
   if not anchor_ending:
    # anchor was the last line without a terminator: terminate it so the
    # inserted line can follow; the inserted line keeps the file unterminated
    oldend[-1] = default_ending
   oldrec.append(change.newtext)
   oldend.append(anchor_ending)
   recs[irec] = oldrec
  elif code == 'del':
   # remove text from end
   oldrec.pop()  # remove last record
   oldend.pop()
   recs[irec] = oldrec
 # write all records to fileout (newline='' writes the stored terminators
 # verbatim instead of translating them to the platform ending)
 fout = open(fileout, 'w', encoding='utf-8', newline='')
 nout = 0
 for rec, rec_endings in zip(recs, endings):
  # rec is a list of strings, possibly empty
  for text, ending in zip(rec, rec_endings):
   fout.write("%s%s" % (text, ending))
   nout = nout + 1
 fout.close()
 # write summary of changes performed
 print(nout,"records written to",fileout)
 print("%s change transactions from %s" % (len(changes),changein))
 # summary of types of changes transacted
 codes = counter.keys()
 outarr = ["%s of type %s"%(counter[key],key) for key in codes]
 out = ', '.join(outarr)
 print(out)
if __name__=="__main__":
 filein = sys.argv[1]
 changein = sys.argv[2]
 fileout = sys.argv[3]
 update(filein,changein,fileout)

