"""Automated tests for tools/sha_lookup.py (unittest; no pytest, no database, no network).
Unit tests use synthetic maps and a throw-away git repo in a temp dir.
Integration tests (class RealPreviewMap) use the t44ua12 preview map and, when present, the isolated mirror
given by $SHA_LOOKUP_MIRROR; they are skipped (not failed) when those inputs are absent."""
import io, json, os, subprocess, sys, tempfile, unittest, contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import sha_lookup as sl  # noqa: E402

HDR = "old_sha\tnew_sha_preview\told_tree\tnew_tree\tstatus\tsuperseded_by\n"
A = "a" * 40; B = "b" * 40; T1 = "1" * 40; T2 = "2" * 40
AB1 = "abcdef1" + "0" * 33; AB2 = "abcdef1" + "1" * 33


def write(tmp, text, name="m.tsv"):
    p = os.path.join(tmp, name)
    with open(p, "w") as f:
        f.write(text)
    return p


def run_cli(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        rc = sl.main(argv)
    return rc, out.getvalue()


class MapIntegrity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_valid_map_loads(self):
        rows, news = sl.load_map(write(self.tmp, HDR + f"{A}\t{B}\t{T1}\t{T2}\tMAPPED\t\n"))
        self.assertEqual(rows[A]["new"], B); self.assertEqual(news[B], A)

    def test_bad_header_rejected(self):
        with self.assertRaises(sl.MapError):
            sl.load_map(write(self.tmp, "x\ty\n"))

    def test_duplicate_old_rejected(self):
        with self.assertRaises(sl.MapError):
            sl.load_map(write(self.tmp, HDR + f"{A}\t{B}\t{T1}\t{T2}\tMAPPED\t\n{A}\t{'c'*40}\t{T1}\t{T2}\tMAPPED\t\n"))

    def test_non_injective_new_rejected(self):
        with self.assertRaises(sl.MapError):
            sl.load_map(write(self.tmp, HDR + f"{A}\t{B}\t{T1}\t{T2}\tMAPPED\t\n{'c'*40}\t{B}\t{T1}\t{T2}\tMAPPED\t\n"))

    def test_excluded_row_must_point_to_mapped(self):
        with self.assertRaises(sl.MapError):
            sl.load_map(write(self.tmp, HDR + f"{A}\t\t{T1}\t\tEXCLUDED_REFLOG_ONLY\t{'d'*40}\n"))

    def test_excluded_row_must_not_have_new(self):
        with self.assertRaises(sl.MapError):
            sl.load_map(write(self.tmp, HDR + f"{A}\t{B}\t{T1}\t{T2}\tMAPPED\t\n{'c'*40}\t{'e'*40}\t{T1}\t\tEXCLUDED_REFLOG_ONLY\t{A}\n"))

    def test_bad_status_rejected(self):
        with self.assertRaises(sl.MapError):
            sl.load_map(write(self.tmp, HDR + f"{A}\t{B}\t{T1}\t{T2}\tREPLACED\t\n"))

    def test_cli_map_error_exit_2(self):
        rc, _ = run_cli(["check", "--map", write(self.tmp, "bad\n")])
        self.assertEqual(rc, 2)


class Resolve(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.map = write(self.tmp, HDR + f"{A}\t{B}\t{T1}\t{T2}\tMAPPED\t\n"
                         f"{AB1}\t{'c'*40}\t{T1}\t{T2}\tMAPPED\t\n{AB2}\t{'d'*40}\t{T1}\t{T2}\tMAPPED\t\n"
                         f"{'e'*40}\t\t{T1}\t\tEXCLUDED_REFLOG_ONLY\t{A}\n")
        self.rows, self.news = sl.load_map(self.map)

    def test_full_sha(self):
        r = sl.resolve(self.rows, A); self.assertEqual((r["status"], r["new"]), ("MAPPED", B))

    def test_short_prefix_7(self):
        self.assertEqual(sl.resolve(self.rows, "aaaaaaa")["new"], B)

    def test_uppercase_normalised(self):
        self.assertEqual(sl.resolve(self.rows, "AAAAAAAA")["new"], B)

    def test_ambiguous_prefix_lists_candidates(self):
        r = sl.resolve(self.rows, "abcdef1"); self.assertEqual(r["status"], "AMBIGUOUS"); self.assertEqual(len(r["candidates"]), 2)

    def test_longer_prefix_disambiguates(self):
        self.assertEqual(sl.resolve(self.rows, "abcdef11")["new"], "d" * 40)

    def test_not_found(self):
        self.assertEqual(sl.resolve(self.rows, "1234567")["status"], "NOT_FOUND")

    def test_too_short_invalid(self):
        self.assertEqual(sl.resolve(self.rows, "aaaaaa")["status"], "INVALID")

    def test_non_hex_invalid(self):
        self.assertEqual(sl.resolve(self.rows, "zzzzzzz")["status"], "INVALID")

    def test_too_long_invalid(self):
        self.assertEqual(sl.resolve(self.rows, "a" * 41)["status"], "INVALID")

    def test_excluded_reflog_only_points_to_successor(self):
        r = sl.resolve(self.rows, "eeeeeee")
        self.assertEqual(r["status"], "EXCLUDED_REFLOG_ONLY"); self.assertIsNone(r["new"])
        self.assertEqual((r["superseded_by_old"], r["superseded_by_new"]), (A, B))

    def test_reverse(self):
        self.assertEqual(sl.reverse(self.news, "bbbbbbb")["old"], A)
        self.assertEqual(sl.reverse(self.news, "aaaaaaa")["status"], "NOT_FOUND")

    def test_cli_exit_codes(self):
        self.assertEqual(run_cli(["resolve", "--map", self.map, "aaaaaaa"])[0], 0)
        self.assertEqual(run_cli(["resolve", "--map", self.map, "eeeeeee"])[0], 0)
        self.assertEqual(run_cli(["resolve", "--map", self.map, "1234567"])[0], 3)
        self.assertEqual(run_cli(["resolve", "--map", self.map, "abcdef1"])[0], 3)
        self.assertEqual(run_cli(["nonsense", "--map", self.map, "x"])[0], 2)


class Scan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.map = write(self.tmp, HDR + f"{A}\t{B}\t{T1}\t{T2}\tMAPPED\t\n{'e'*40}\t\t{T1}\t\tEXCLUDED_REFLOG_ONLY\t{A}\n")
        self.rows, _ = sl.load_map(self.map)
        self.secret = "SECRET_VALUE_12345.678"
        self.f = write(self.tmp, f'{{"commit": "{A}", "note": "{self.secret}"}}\n'
                       f"short aaaaaaa and eeeeeee\n"
                       f"sha256 {'f'*64}\n"              # 64-hex content hash: not a commit ref
                       f"word deadbeefcafe unrelated\n"
                       f"upper {A.upper()} and letter-prefixed g{A}\n", "f.jsonl")

    def test_counts(self):
        per, refs = sl.scan(self.rows, [self.f])
        c = per[self.f]
        self.assertEqual((c["MAPPED"], c["EXCLUDED_REFLOG_ONLY"]), (4, 1))   # incl. upper-case and letter-prefixed tokens
        self.assertEqual(c["non_commit_hex_tokens"], 1)   # deadbeefcafe; the 64-hex hash is not tokenised at all

    def test_scan_never_prints_line_content(self):
        rc, out = run_cli(["scan", "--map", self.map, self.f])
        self.assertEqual(rc, 0)
        self.assertNotIn(self.secret, out); self.assertNotIn("note", out)

    def test_scan_does_not_modify_file(self):
        def snap():
            with open(self.f, "rb") as fh:
                return os.stat(self.f).st_mtime_ns, fh.read()
        before = snap()
        sl.scan(self.rows, [self.f])
        self.assertEqual(before, snap())


class VerifyAgainstGit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "r")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        with open(os.path.join(self.repo, "x.txt"), "w") as f:
            f.write("synthetic\n")
        subprocess.run(["git", "-C", self.repo, "add", "x.txt"], check=True)
        subprocess.run(["git", "-C", self.repo, "commit", "-q", "-m", "c"], check=True, env=env)
        g = lambda *a: subprocess.run(["git", "-C", self.repo, *a], capture_output=True, text=True).stdout.strip()
        self.c, self.t = g("rev-parse", "HEAD"), g("rev-parse", "HEAD^{tree}")
        self.gd = os.path.join(self.repo, ".git")

    def _map(self, new, tree):
        return sl.load_map(write(self.tmp, HDR + f"{A}\t{new}\t{T1}\t{tree}\tMAPPED\t\n"))[0]

    def test_ok(self):
        r = sl.verify(self._map(self.c, self.t), self.gd); self.assertEqual((r["checked"], r["ok"]), (1, 1))

    def test_tree_mismatch(self):
        r = sl.verify(self._map(self.c, T2), self.gd); self.assertEqual(r["tree_mismatch"], [self.c])

    def test_missing_commit(self):
        r = sl.verify(self._map("9" * 40, self.t), self.gd); self.assertEqual(r["missing"], ["9" * 40])


MAP = os.path.join(HERE, "..", "tables", "SHA_MAP_commits_preview_C.tsv")
MIRROR = os.environ.get("SHA_LOOKUP_MIRROR", "")


@unittest.skipUnless(os.path.exists(MAP), "preview map not present")
class RealPreviewMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.news = sl.load_map(MAP)

    def test_row_counts(self):
        st = [r["status"] for r in self.rows.values()]
        self.assertEqual((st.count("MAPPED"), st.count("EXCLUDED_REFLOG_ONLY")), (205, 2))

    def test_anchors_resolve_unambiguously(self):
        for a in ("9a4cb1d", "aa5a98c", "f4b7f32", "61b014b", "e04428e", "7c3e4b7", "315f229", "3d4b4de", "c194df0", "3a079d7"):
            self.assertEqual(sl.resolve(self.rows, a)["status"], "MAPPED", a)

    def test_eight_message_commits_resolve(self):
        for a in "05ff22b 4fc8781 6f69ce2 734cadd 7d9fb0b b816720 d0a0f09 f5d8b3c".split():
            self.assertEqual(sl.resolve(self.rows, a)["status"], "MAPPED", a)

    def test_reflog_only_excluded(self):
        for a, s in (("0e4b693", "3f9b466"), ("42994b4", "31325b8")):
            r = sl.resolve(self.rows, a)
            self.assertEqual(r["status"], "EXCLUDED_REFLOG_ONLY"); self.assertTrue(r["superseded_by_old"].startswith(s))

    def test_old_trees_of_reflog_only_equal_successor_old_trees(self):
        for a, s in (("0e4b693", "3f9b466"), ("42994b4", "31325b8")):
            r = self.rows[sl.resolve(self.rows, a)["old"]]
            self.assertEqual(r["old_tree"], self.rows[r["superseded_by"]]["old_tree"])

    @unittest.skipUnless(MIRROR and os.path.isdir(MIRROR), "isolated mirror not given")
    def test_verify_against_isolated_mirror(self):
        r = sl.verify(self.rows, MIRROR)
        self.assertEqual((r["checked"], r["ok"], r["missing"], r["tree_mismatch"]), (205, 205, [], []))


if __name__ == "__main__":
    unittest.main(verbosity=2)
