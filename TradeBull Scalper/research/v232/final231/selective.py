from pathlib import Path
root=Path(__file__).resolve().parent
src=(root/'TradeBullShadow.mq5').read_text()
marker='   if(active>=20)'
assert src.count(marker)==1
src=src.replace(marker,'''   if(why=="pass" && (btc || strong==0)) why="research_only";
'''+marker).replace('TB231','TB231S').replace('2.31   SHADOW','2.31 SELECTIVE   SHADOW')
(root/'TradeBullSelective.mq5').write_text(src)

