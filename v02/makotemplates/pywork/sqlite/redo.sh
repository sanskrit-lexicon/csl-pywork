sqlitedb="${dictlo}.sqlite"
xml="../${dictlo}.xml"
echo "remaking $sqlitedb from $xml with python..."
# Fail-closed (bughunt 08.12.2026 HIGH-2): without this the mv below shipped
# the half-built (or empty) sqlite into web/ after sqlite.py died.
python3 sqlite.py $xml $sqlitedb || exit 1
echo "moving $sqlitedb to web/sqlite/"
mv ${dictlo}.sqlite ../../web/sqlite/ || exit 1
