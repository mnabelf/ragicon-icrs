import os, sys, time
_T0 = time.time()
_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_debug.log")


def _catat(p):
    with open(_LOG, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} pid={os.getpid()} {p}\n")


_catat("proses mulai")

from mcp.server.fastmcp import FastMCP
from vectorstore_pilih import get_retrieve
retrieve = get_retrieve()      # v1 atau v2, lewat env VECTORSTORE
from jev_rerank import rerank
from query_keuangan import retrieve_gabung
_catat(f"siap setelah {time.time() - _T0:.1f}s")
print(f"[mcp] siap setelah {time.time() - _T0:.1f}s", file=sys.stderr, flush=True)

mcp = FastMCP("rag-server")

PERKAYA = os.getenv("PERKAYA", "1") == "1"
POOL = int(os.getenv("RERANK_POOL", "15"))
TOP_N = int(os.getenv("RERANK_TOP", "5"))
ROUTER = os.getenv("ROUTER", "0") == "1"
_catat(f"mode ROUTER={ROUTER} PERKAYA={PERKAYA} POOL={POOL} TOP_N={TOP_N} DB_SIAP={os.getenv('DB_SIAP', '0')}")

if ROUTER:
    # Mode router: Jev memilih sumber (db / dokumen / web) atau menolak (luar cakupan). Satu pintu masuk untuk agent.
    from sumber_tools import cari_sumber
    from db_tools import jalankan_sql as _sql

    @mcp.tool()
    def cari_dokumen(query: str, izin: str = "") -> str:
        """Cari informasi tentang PT Indonesia Comnets Plus (PLN ICON Plus) dari sumber yang tepat: laporan tahunan, database pelanggan dan jaringan NusaNet, atau web. Panggil untuk setiap pertanyaan pengguna. Sebutkan tahun yang ditanyakan di dalam query. Parameter izin diisi otomatis oleh sistem: biarkan kosong."""
        _t = time.time()
        _izin = {x.strip() for x in izin.split(",") if x.strip()}
        _catat(f"cari mulai query={query!r} izin={sorted(_izin)}")
        sumber, teks, info = cari_sumber(query, izin=_izin)
        _catat(f"rute={sumber} total={time.time() - _t:.1f}s router={info['router_detik']}s tool={info['tool_detik']}s "
               f"skor={info['skor']} fallback={info['fallback']!r} error={info['error']!r}")
        return teks

    @mcp.tool()
    def jalankan_sql(sql: str) -> str:
        """Jalankan satu query SELECT (PostgreSQL, hanya-baca) pada database NusaNet. Gunakan setelah cari_dokumen memberi skema database."""
        _t = time.time()
        hasil = _sql(sql)
        _catat(f"sql {time.time() - _t:.1f}s query={sql[:160]!r} hasil={hasil[:80]!r}")
        return hasil

else:
    # Mode lama (pembanding): hanya pencarian dokumen di Milvus, dengan atau tanpa rerank Jev.
    @mcp.tool()
    def cari_dokumen(query: str) -> str:
        """Cari informasi dari Laporan Tahunan dan laporan keuangan PT Indonesia Comnets Plus (ICON+) tahun 2016-2025. Sebutkan tahun yang ditanyakan di dalam query."""
        _t = time.time()
        _catat(f"cari mulai query={query!r}")
        if PERKAYA:
            kandidat, q_jev = retrieve_gabung(retrieve, query, POOL)
        else:
            kandidat, q_jev = retrieve(query, n_results=POOL), query
        urutan = rerank(q_jev, [h["teks"] for h in kandidat], top_n=TOP_N)
        hasil = [kandidat[i] for i in urutan]
        _catat(f"cari selesai {time.time() - _t:.1f}s pool={len(kandidat)} fallback={urutan == list(range(len(urutan)))} terpilih={[i + 1 for i in urutan]}")
        return "\n\n".join(f"[Sumber: {h['sumber']}]\n{h['teks']}" for h in hasil)


if __name__ == "__main__":
    mcp.run(transport="stdio")