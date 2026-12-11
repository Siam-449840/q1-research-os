"""P14 friction fixes from the p2-release-drift-pilot run: E114 word boundary, E115 formula scope, archive lint
scope, retained runs (E31), volatile git files in dataset hashes (E104) and owner rehash of a dataset."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402,F401

rosqa = rosctl.rosqa


class TestGenomicTriggerWordBoundary(unittest.TestCase):
    MSG = "genomic work must pin reference genome/annotation versions [E114]"

    def blocked(self, text):
        return any(self.MSG in b for b in rosqa.check_protocol_requirements(text)[0])

    def test_words_containing_sequenc_do_not_trigger(self):
        for text in ("As a consequence, older releases fail.", "Consequences are reported.",
                     "consequent pairs are compared", "the subsequence of releases"):
            self.assertFalse(self.blocked(text), text)

    def test_real_sequencing_still_triggers(self):
        for text in ("We sequenced 40 accessions.", "RNA sequencing of leaves", "Sequence reads were aligned."):
            self.assertTrue(self.blocked(text), text)



SCHEMA_HEAD = "file,column,type,unit,min,max,date_format,coded_numeric,notes\n"
HUMAN = mock.patch.object(rosctl, "approval_refusal", return_value="")


def e115(rep):
    return [b for b in rep.blockers if "[E115]" in b]


class TestFactorFormulaScope(ProjectCase):
    """#33: E115 checks covariates only, of the datasets the script reads, and never Python's bitwise ~."""

    def schema(self, *rows):
        self.write("data/SCHEMA.csv", SCHEMA_HEAD + "".join(r + "\n" for r in rows))

    def test_python_bitwise_not_is_not_a_formula(self):
        self.schema("data/raw/x.csv,held,categorical,,,,,yes,", "data/raw/x.csv,grp,categorical,,,,,yes,")
        self.write("analysis/m.py", "train = X[~held]\nmask = ~grp & ok\n")
        self.assertEqual(e115(rosctl.check_code(self.proj)), [])

    def test_python_string_formula_still_blocks(self):
        self.schema("data/raw/x.csv,treatment,categorical,,,,,yes,")
        self.write("analysis/m.py", "df = read('x.csv')\nm = smf.ols('yield ~ treatment + block', df)\n")
        self.assertEqual(len(e115(rosctl.check_code(self.proj))), 1)

    def test_outcome_on_the_left_is_ignored(self):
        self.schema("data/raw/x.csv,case,categorical,,,,,yes,")
        self.write("analysis/m.R", "fit <- glm(case ~ dose, data = d)\n")
        self.assertEqual(e115(rosctl.check_code(self.proj)), [])
        self.write("analysis/m.R", "fit <- glm(y ~ dose + case, data = d)\n")
        self.assertEqual(len(e115(rosctl.check_code(self.proj))), 1)

    def test_r_comment_after_formula_is_ignored(self):
        self.schema("data/raw/x.csv,site,categorical,,,,,yes,")
        self.write("analysis/m.R", "fit <- lm(y ~ dose, data = d)  # site handled later\n")
        self.assertEqual(e115(rosctl.check_code(self.proj)), [])

    def test_binary_column_by_schema_bounds_or_data_values(self):
        self.schema("data/raw/x.csv,sex,categorical,,0,1,,yes,", "data/processed/b.csv,oc,categorical,,,,,yes,",
                    "data/processed/b.csv,site,categorical,,,,,yes,")
        self.write("data/processed/b.csv", "y,oc,site\n1,0,1\n0,1,2\n1,1,3\n")
        self.write("analysis/m.R", "d <- read.csv('data/processed/b.csv')\nfit <- glm(y ~ sex + oc + site, data = d)\n")
        found = e115(rosctl.check_code(self.proj))
        self.assertEqual(len(found), 1)
        self.assertIn("'site'", found[0])

    def test_columns_are_scoped_to_the_datasets_the_script_names(self):
        self.schema("data/processed/a.csv,region,categorical,,,,,yes,", "data/processed/b.csv,dose,categorical,,,,,yes,")
        self.write("analysis/m.R", "d <- read.csv('data/processed/a.csv')\nfit <- lm(y ~ dose + x, data = d)\n")
        self.assertEqual(e115(rosctl.check_code(self.proj)), [])  # dose is a column of b.csv, not of a.csv
        self.write("analysis/n.R", "d <- read.csv(file)\nfit <- lm(y ~ dose, data = d)\n")  # names no dataset
        self.assertEqual(len(e115(rosctl.check_code(self.proj))), 1)

    def test_numbered_dataset_family_matches_a_glob_pattern(self):
        self.schema("data/processed/sim_01.csv,pkg,categorical,,,,,yes,")
        self.write("data/processed/sim_01.csv", "y,pkg\n1,0\n0,2\n")
        self.write("analysis/m.R", "for (p in list.files(dir, pattern = '^sim_.*')) fit <- glm(y ~ pkg, data = d)\n")
        self.assertEqual(len(e115(rosctl.check_code(self.proj))), 1)

    def test_one_finding_per_file_line_column(self):
        self.schema("data/raw/a.csv,site,categorical,,,,,yes,", "data/raw/b.csv,site,categorical,,,,,yes,")
        self.write("analysis/m.R", "fit <- lm(y ~ site + site:x, data = d)\n")
        self.assertEqual(len(e115(rosctl.check_code(self.proj))), 1)

    def test_factor_wrapped_and_annotated_lines_pass(self):
        self.schema("data/raw/x.csv,site,categorical,,,,,yes,")
        self.write("analysis/m.R", "fit <- lm(y ~ factor(site), data = d)\n")
        self.assertEqual(e115(rosctl.check_code(self.proj)), [])
        self.write("analysis/m.R", "fit <- lm(y ~ site, data = d)  # ros: allow-factor site is an ordered dose level\n")
        self.assertEqual(e115(rosctl.check_code(self.proj)), [])
        self.write("analysis/m.R", "fit <- lm(y ~ site, data = d)  # ros: allow-factor ok\n")  # reason too short
        self.assertEqual(len(e115(rosctl.check_code(self.proj))), 1)

    def test_bare_column_names_still_supported(self):
        f = self.write("analysis/m.py", "m = ols('y ~ treatment', df)\n")
        self.assertEqual(len(rosqa.check_factor_formulas([f], self.proj, ["treatment"])[0]), 1)


class TestArchiveExcludedFromLint(ProjectCase):
    """#34/#35: analysis/archive/ is not linted, but stays a hashed run input."""

    def test_archive_not_linted_but_hashed(self):
        self.write("analysis/archive/old_v1.py", "try:\n    x = 1\nexcept Exception:\n    pass\n")
        self.write("analysis/live.py", "x = 1\n")
        files = [p.relative_to(self.proj).as_posix() for p in rosctl.analysis_code_files(self.proj)]
        self.assertEqual(files, ["analysis/live.py"])
        self.assertNotIn("[E101]", " ".join(rosctl.check_code(self.proj).blockers))
        self.assertIn("analysis/archive/old_v1.py", rosctl.analysis_inputs(self.proj))

    def test_live_code_still_linted(self):
        self.write("analysis/live.py", "try:\n    x = 1\nexcept Exception:\n    pass\n")
        self.assertIn("[E101]", " ".join(rosctl.check_code(self.proj).blockers))

    def test_folder_named_archive_inside_a_subfolder_is_still_linted(self):
        self.write("analysis/pkg/archive/x.py", "try:\n    x = 1\nexcept Exception:\n    pass\n")
        self.assertIn("[E101]", " ".join(rosctl.check_code(self.proj).blockers))


class TestVolatileGitFiles(unittest.TestCase):
    """#36a: .git/index, FETCH_HEAD, ORIG_HEAD and .git/logs/ are not part of a dataset hash; the rest is."""

    def test_volatile_paths(self):
        v = rosctl.rosauto.volatile_git_file
        for rel in [".git/index", ".git/FETCH_HEAD", ".git/ORIG_HEAD", ".git/logs/HEAD", ".git/logs/refs/heads/main",
                    "sub/.git/index"]:
            self.assertTrue(v(Path(rel)), rel)
        for rel in [".git/HEAD", ".git/packed-refs", ".git/refs/heads/main", ".git/objects/pack/p.pack", "index",
                    "logs/run.txt", ".git/config", "src/.git_index"]:
            self.assertFalse(v(Path(rel)), rel)


class TestDatasetHashIgnoresGitBookkeeping(ProjectCase):
    def test_hash_stable_under_index_change_and_sensitive_to_content(self):
        d = self.proj / "data/raw/repo"
        self.write("data/raw/repo/a.txt", "data\n")
        self.write("data/raw/repo/.git/HEAD", "ref: refs/heads/main\n")
        self.write("data/raw/repo/.git/index", "v1")
        h = lambda: rosctl.rosauto.dataset_hash(d, rosctl.sha256_file)  # noqa: E731
        before = h()
        self.write("data/raw/repo/.git/index", "v2 refreshed by git status")
        self.write("data/raw/repo/.git/logs/HEAD", "reflog line")
        self.write("data/raw/repo/.git/FETCH_HEAD", "x")
        self.assertEqual(h(), before)
        self.write("data/raw/repo/.git/HEAD", "ref: refs/heads/other\n")
        self.assertNotEqual(h(), before)
        self.write("data/raw/repo/.git/HEAD", "ref: refs/heads/main\n")
        self.assertEqual(h(), before)
        self.write("data/raw/repo/a.txt", "changed\n")
        self.assertNotEqual(h(), before)


PROV_HEAD = "dataset_id,name,source_url,version_or_access_date,license,path,sha256,size_bytes,notes\n"


@unittest.skipUnless(shutil.which("git"), "git not installed")
class TestRehashData(ProjectCase):
    """#36b: owner-only rehash of a git-clone dataset, only after git proves content and HEAD are unchanged."""

    def git(self, *cmd):
        return subprocess.run(["git", "-C", str(self.repo), *cmd], check=True, capture_output=True, text=True,
                              env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t",
                                   "GIT_COMMITTER_EMAIL": "t@x", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
                                   "HOME": self.tmp.name}).stdout.strip()

    def setUp(self):
        super().setUp()
        self.repo = self.proj / "data/raw/D3"
        self.write("data/raw/D3/model.py", "print(1)\n")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")
        self.head = self.git("rev-parse", "HEAD")
        self.old = "0" * 64  # stale recorded hash, as after git rewrote .git/index
        self.write("ledgers/DATA_PROVENANCE.csv", PROV_HEAD + f"D3,repo,https://example.org/r.git,2026-12-01,MIT,"
                   f"data/raw/D3,{self.old},1,git clone at HEAD {self.head}\n")
        self.write("data/raw/plain.csv", "a\n1\n")

    def prov(self):
        import csv
        with (self.proj / "ledgers/DATA_PROVENANCE.csv").open(encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))

    def test_agent_is_refused(self):
        code, out = quiet(rosctl.main, ["rehash-data", "D3", "--reason", "git status rewrote the index file"])
        self.assertEqual(code, 3)
        self.assertEqual(self.prov()[0]["sha256"], self.old)

    def test_owner_rehash_logs_old_and_new_hash(self):
        with HUMAN:
            code, out = quiet(rosctl.main, ["rehash-data", "D3", "--reason", "git status rewrote the index file"])
        self.assertEqual(code, 0, out)
        row = self.prov()[0]
        new = rosctl.rosauto.dataset_hash(self.repo, rosctl.sha256_file)
        self.assertEqual(row["sha256"], new)
        self.assertIn(f"{self.old} -> {new}", row["notes"])
        self.assertIn(f"git clone at HEAD {self.head}", row["notes"])  # original note kept
        entries, problems = rosctl.read_manifest(self.proj)
        self.assertEqual(problems, [])
        last = entries[-1]
        self.assertEqual((last["event"], last["old_sha256"], last["new_sha256"], last["git_head"]),
                         ("rehash-data", self.old, new, self.head))

    def test_modified_tracked_file_is_refused(self):
        self.write("data/raw/D3/model.py", "print(2)\n")
        with HUMAN:
            code, out = quiet(rosctl.main, ["rehash-data", "D3", "--reason", "git status rewrote the index file"])
        self.assertEqual(code, 2)
        self.assertIn("differs from HEAD", out)

    def test_untracked_file_is_refused(self):
        self.write("data/raw/D3/extra.csv", "new\n")
        with HUMAN:
            code, out = quiet(rosctl.main, ["rehash-data", "D3", "--reason", "git status rewrote the index file"])
        self.assertEqual(code, 2)

    def test_moved_head_is_refused(self):
        self.write("data/raw/D3/model.py", "print(3)\n")
        self.git("commit", "-qam", "second")
        with HUMAN:
            code, out = quiet(rosctl.main, ["rehash-data", "D3", "--reason", "git status rewrote the index file"])
        self.assertEqual(code, 2)
        self.assertIn("DATA_PROVENANCE records", out)

    def test_mode_only_change_is_accepted(self):
        (self.repo / "model.py").chmod(0o444)
        with HUMAN:
            code, out = quiet(rosctl.main, ["rehash-data", "D3", "--reason", "read-only chmod plus git index refresh"])
        self.assertEqual(code, 0, out)

    def test_non_git_dataset_is_refused(self):
        with (self.proj / "ledgers/DATA_PROVENANCE.csv").open("a", encoding="utf-8") as fh:
            fh.write(f"D9,plain,https://example.org/p.csv,2026-12-01,CC0,data/raw/plain.csv,{self.old},1,\n")
        with HUMAN:
            code, out = quiet(rosctl.main, ["rehash-data", "D9", "--reason", "content changed after the download"])
        self.assertEqual(code, 2)
        self.assertIn("not a git clone", out)

    def test_short_reason_is_refused(self):
        with HUMAN:
            code, _ = quiet(rosctl.main, ["rehash-data", "D3", "--reason", "index"])
        self.assertEqual(code, 2)


RUN_LOG_HEAD = "timestamp_utc,command,commit,exit_code,duration_s,outputs\n"


class TestRetainRun(ProjectCase):
    """#31: owner-only retain-run turns E31 into a warning while every byte matches, and never allows a citation."""

    FOLDER = "results/run_v1/nc1_20261130T134335Z"

    def setUp(self):
        super().setUp()
        self.write(f"{self.FOLDER}/a/out.csv", "s,v\nS01,1\n")
        self.write(f"{self.FOLDER}/environment.json", "{}\n")
        self.write("ledgers/RUN_LOG.csv", RUN_LOG_HEAD +
                   "2026-11-30T13:43:07Z,python a.py --mode determinism,abc,0,60.6,\n"
                   "2026-11-30T14:45:00Z,python a.py --mode nc1,abc,1,3685.0,\n")

    def e31(self):
        rep = rosctl.check_outputs(self.proj)
        return [b for b in rep.blockers if self.FOLDER in b], [w for w in rep.warnings if self.FOLDER in w]

    def retain(self, *extra, reason="harness stopped the run after a scenario hang"):
        with HUMAN:
            return quiet(rosctl.main, ["retain-run", self.FOLDER, "--reason", reason, *extra])

    def test_unretained_failed_run_blocks(self):
        blocked, warned = self.e31()
        self.assertEqual(len(blocked), 2)
        self.assertEqual(warned, [])

    def test_agent_is_refused(self):
        code, _ = quiet(rosctl.main, ["retain-run", self.FOLDER, "--reason", "harness stopped the run after a hang"])
        self.assertEqual(code, 3)
        self.assertFalse((self.proj / "ledgers/RETAINED_RUNS.jsonl").exists())

    def test_owner_retain_downgrades_to_warning_with_run_log_reference(self):
        code, out = self.retain()
        self.assertEqual(code, 0, out)
        entry = json.loads((self.proj / "ledgers/RETAINED_RUNS.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(entry["run_log"]["exit_code"], "1")  # started 13:43:35 = folder stamp
        self.assertEqual(sorted(entry["files"]), [f"{self.FOLDER}/a/out.csv", f"{self.FOLDER}/environment.json"])
        self.assertEqual(entry["files"][f"{self.FOLDER}/a/out.csv"],
                         rosctl.sha256_file(self.proj / self.FOLDER / "a/out.csv"))
        blocked, warned = self.e31()
        self.assertEqual(blocked, [])
        self.assertEqual(len(warned), 1)
        self.assertIn("2 file(s)", warned[0])
        entries, problems = rosctl.read_manifest(self.proj)
        self.assertEqual(problems, [])
        self.assertEqual((entries[-1]["event"], entries[-1]["retained"]), ("retain-run", entry["hash"]))

    def test_changed_byte_blocks_again(self):
        self.retain()
        self.write(f"{self.FOLDER}/a/out.csv", "s,v\nS01,2\n")
        blocked, _ = self.e31()
        self.assertTrue(any("changed after the owner retained" in b for b in blocked))

    def test_deleted_file_blocks(self):
        self.retain()
        (self.proj / self.FOLDER / "environment.json").unlink()
        blocked, _ = self.e31()
        self.assertTrue(any("is missing" in b for b in blocked))

    def test_citation_is_refused_and_blocked(self):
        cite = ("number_id,value,manuscript_location,results_file,locator,script,notes\n"
                f"n1,1,R,{self.FOLDER}/a/out.csv,line:2,a.py,\n")
        self.write("ledgers/NUMBER_PROVENANCE.csv", cite)
        code, out = self.retain()
        self.assertEqual(code, 2)
        self.assertIn("cited", out)
        self.write("ledgers/NUMBER_PROVENANCE.csv", cite.splitlines()[0] + "\n")
        self.assertEqual(self.retain()[0], 0)
        self.write("ledgers/NUMBER_PROVENANCE.csv", cite)
        blocked, _ = self.e31()
        self.assertTrue(any("never evidence" in b for b in blocked))

    def test_hand_written_or_edited_ledger_blocks(self):
        self.retain()
        path = self.proj / "ledgers/RETAINED_RUNS.jsonl"
        entry = json.loads(path.read_text(encoding="utf-8"))
        entry["reason"] = "edited by hand to change the reason text"
        path.write_text(json.dumps(entry) + "\n", encoding="utf-8")
        self.assertTrue(any("hash chain" in b for b in rosctl.check_outputs(self.proj).blockers))
        entry["hash"] = rosctl.retained_entry_hash(entry)  # recomputed, but not chained into STAGE_MANIFEST
        path.write_text(json.dumps(entry) + "\n", encoding="utf-8")
        self.assertTrue(any("no 'retain-run' entry" in b for b in rosctl.check_outputs(self.proj).blockers))

    def test_no_run_log_match_needs_explicit_reference(self):
        self.write("ledgers/RUN_LOG.csv", RUN_LOG_HEAD)
        code, out = self.retain()
        self.assertEqual(code, 2)
        self.assertIn("--decision", out)
        self.write("ledgers/DECISION_LOG.csv", "timestamp_utc,stage,decision,rationale,decided_by\n"
                   f"2026-11-30T14:45:06Z,analysis,NC1 ({self.FOLDER}) was stopped,hang,owner\n")
        code, out = self.retain("--decision", "2026-11-30T14:45:06Z")
        self.assertEqual(code, 0, out)

    def test_retaining_twice_or_outside_results_is_refused(self):
        self.assertEqual(self.retain()[0], 0)
        self.assertEqual(self.retain()[0], 2)
        with HUMAN:
            code, _ = quiet(rosctl.main, ["retain-run", "analysis", "--reason", "this is not a results folder at all"])
        self.assertEqual(code, 2)

    def test_files_are_never_deleted(self):
        before = sorted(p.relative_to(self.proj) for p in (self.proj / self.FOLDER).rglob("*"))
        self.retain()
        self.assertEqual(sorted(p.relative_to(self.proj) for p in (self.proj / self.FOLDER).rglob("*")), before)


if __name__ == "__main__":
    unittest.main()
