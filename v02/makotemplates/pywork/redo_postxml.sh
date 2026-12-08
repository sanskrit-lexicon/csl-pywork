# 
# 0. copy xxxheader.xml from pywork to web
unset CDPATH
echo "BEGIN pywork/redo_postxml.sh"
echo "cp ${dictlo}header.xml ../web/"
cp ${dictlo}header.xml ../web/ || exit 1
echo ""
# 1. Redo web/xxx.sqlite
echo "BEGIN sqlite"
cd sqlite || exit 1
output=$(sh redo.sh 2>&1)
redo_status=$?
printf "%s\n" "$output" | awk '
{
  ok=0
  if ($0 ~ /^remaking .*\.sqlite from \.\..*\.xml with python\.\.\.$/) ok=1
  if ($0 ~ /^sqlite\.py: dictionary code= .*$/) ok=1
  if ($0 ~ /^[0-9]+ lines read from \.\.\/.*\.xml$/) ok=1
  if ($0 ~ /^create_index takes [0-9.]+ seconds$/) ok=1
  if ($0 ~ /^[0-9]+ rows written to .*\.sqlite$/) ok=1
  if ($0 ~ /^[0-9.]+ seconds for batch size [0-9]+$/) ok=1
  if ($0 ~ /^moving .*\.sqlite to web\/sqlite\/$/) ok=1
  if (ok) { print }
  else { printf "\033[31m%s\033[0m\n", $0 }
}
'
# Fail-closed (bughunt 08.12.2026 HIGH-2): the awk above is the diagnostic
# filter, not a gate -- a failed sqlite build must stop the pipeline here.
if [ $redo_status -ne 0 ]; then
  echo "STOP redo_postxml.sh: sqlite/redo.sh exited with status $redo_status" >&2
  exit 1
fi
cd ../ # back in pywork
echo "END sqlite"
# 2. redo db (query_dump) for advanced search
cd webtc2 || exit 1
sh redo.sh || exit 1
cd ../ # back to pywork
# For applicable dictionaries, update other web/sqlite databases
# abbreviations
%if dictlo in ['ben','stc','bur','cae','mw','pw','pwg','lan','gra','ap90','pwkvn','bhs','md','ap','ae']:
 cd ${dictlo}ab || exit 1
 sh redo.sh || exit 1
 cd ../ # back to pywork
%endif
# literary source.
%if dictlo in ['mw','pw','pwg','ap90','ben','pwkvn','sch','gra','bhs','ap','ae']:
 cd ${dictlo}auth || exit 1
 sh redo.sh || exit 1
 cd ../ # back to pywork
%endif
# two extra links dbs for mw
%if dictlo == 'mw':
 # Westergaard DAtupAWa links
 cd westmwtab || exit 1
 sh redo.sh || exit 1
 cd ../ # back to pywork
 # Whitney roots links.
 cd whitmwtab || exit 1
 sh redo.sh || exit 1
 cd ../ # back to pywork
%endif
