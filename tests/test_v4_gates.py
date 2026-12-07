"""Tests for Q1 Research OS v4.0 Phase B fail-closed gates (C120–C124)."""
from __future__ import annotations

import json
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402


class TestV4PhaseBGates(ProjectCase):
    def test_c120_caption_ssot_blocks_duplicates_and_syncs_from_manifest(self):
        good_cap = (
            "Fig. 1. Leave-country-out RMSE (t/ha) across 170 countries and 5 folds; "
            "blue bars show gradient boosting, orange bars show OLS, whiskers show 95% bootstrap CI."
        )
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            f'manuscript/figures/fig1.svg,analysis/fig1.py,results/m.json,gap,yes,,CI95,"{good_cap}"\n',
        )
        self.write("manuscript/figures/fig1.svg", '<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="20">RMSE (t/ha)</text></svg>')
        # Mismatched embed caption + duplicated prose caption below figure must both block
        self.write(
            "manuscript/manuscript.md",
            "# T\n\n## Results\n\n![Old mismatched caption.](figures/fig1.svg)\n\n"
            "Fig. 1. Duplicated prose caption written directly under the figure.\n",
        )
        rep = rosctl.check_captions(self.proj)
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.blockers)
        self.assertIn("disagrees with FIGURE_MANIFEST.csv", joined)
        self.assertIn("duplicates a figure caption in prose", joined)

        # Remove duplicate prose caption & run `rosctl sync-captions` -> passes!
        self.write("manuscript/manuscript.md", "# T\n\n## Results\n\n![Old mismatched caption.](figures/fig1.svg)\n")
        code, out = quiet(rosctl.main, ["sync-captions"])
        self.assertEqual(code, 0, out)
        self.assertIn("synced 1", out)
        self.assertTrue(rosctl.check_captions(self.proj).ok, rosctl.check_captions(self.proj).blockers)

        # Duplicating the caption text inside the SVG itself must block
        self.write(
            "manuscript/figures/fig1.svg",
            f'<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="20">{good_cap}</text></svg>',
        )
        rep_img = rosctl.check_captions(self.proj)
        self.assertFalse(rep_img.ok)
        self.assertTrue(any("duplicated inside the image" in b for b in rep_img.blockers))

        # Repeating a multi-panel caption clause verbatim in prose must block
        panel_cap = (
            "Fig. 1. Error drift (t/ha) across 120 sites and 5 folds. "
            "(a) Blue lines show residual drift over ten forecast horizons with shaded 95% CI. "
            "(b) Orange markers show error variance across spatial blocks."
        )
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            f'manuscript/figures/fig1.svg,analysis/fig1.py,results/m.json,drift,yes,,CI95,"{panel_cap}"\n',
        )
        self.write("manuscript/figures/fig1.svg", '<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="20">(a)</text><text x="200" y="20">(b)</text></svg>')
        self.write(
            "manuscript/manuscript.md",
            f"# T\n\n## Results\n\n![{panel_cap}](figures/fig1.svg)\n\n"
            "Blue lines show residual drift over ten forecast horizons with shaded 95% CI.\n",
        )
        rep_panel = rosctl.check_captions(self.proj)
        self.assertFalse(rep_panel.ok)
        self.assertTrue(any("repeated verbatim in main prose" in b for b in rep_panel.blockers))

    def test_c120_caption_completeness_blocks_missing_units_count_panels_and_symbols(self):
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            'manuscript/figures/fig2.svg,analysis/fig2.py,results/m.json,drift,yes,,CI95,"Plot of values for panel (a)."\n',
        )
        self.write(
            "manuscript/figures/fig2.svg",
            '<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="20">(a)</text><text x="200" y="20">(b)</text></svg>',
        )
        self.write("manuscript/manuscript.md", "# T\n\n![Plot of values for panel (a).](figures/fig2.svg)\n")
        rep = rosctl.check_captions(self.proj)
        joined = " | ".join(rep.blockers)
        self.assertIn("omits units", joined)
        self.assertIn("omits sample, scenario, fold", joined)
        self.assertIn("symbols, colours, lines, or error bars", joined)
        self.assertIn("(b)", joined)

    def test_c121_figure_consistency_catches_ghost_panels_units_legend_overlap_and_vars(self):
        self.write(
            "ledgers/NUMBER_PROVENANCE.csv",
            "number_id,value,manuscript_location,results_file,locator,script,notes\n"
            "n1,1.929,manuscript/manuscript.md:3,results/m.json,$.rmse,analysis/m.py,\n",
        )
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            'manuscript/figures/fig4.svg,analysis/fig4.py,results/m.json,heat,yes,,none,'
            '"Fig. 4. Yield error (t/ha) across 50 sites; panel (a) shows baseline 9.999 error."\n',
        )
        # SVG with overlapping text labels + raw snake_case variable name + only panel (a)
        self.write(
            "manuscript/figures/fig4.svg",
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<text x="50" y="50" font-size="12">(a)</text>'
            '<text x="52" y="50" font-size="12">yield_t_ha</text>'
            "</svg>",
        )
        # Script with missing unit on ylabel + legend count mismatch (3 labels for 2 series)
        self.write(
            "analysis/fig4.py",
            'ax.set_ylabel("Yield")\n'
            'ax.plot(x, y1, label="GBM")\n'
            'ax.plot(x, y2, label="OLS")\n'
            'ax.legend(["A", "B", "C"])\n',
        )
        self.write(
            "manuscript/manuscript.md",
            "# T\n\n## Results\n\nAs shown in Fig. 4b, errors rose.\n\n"
            "![Fig. 4. Yield error (t/ha) across 50 sites; panel (a) shows baseline 9.999 error.](figures/fig4.svg)\n",
        )
        rep = rosctl.check_figure_consistency(self.proj)
        joined = " | ".join(rep.blockers)
        self.assertIn("Fig. 4(b)", joined)
        self.assertIn("overlapping SVG text labels", joined)
        self.assertIn("raw snake_case variable", joined)
        self.assertIn("yield_t_ha", joined)
        self.assertIn("has no unit or scale", joined)
        self.assertIn("3 entries for 2", joined)
        self.assertIn("9.999", joined)

    def test_c122_stats_rigor_blocks_naive_bootstrap_holm_bound_vacuous_cv_outliers_and_temporal_gap(self):
        # 1) Naive bootstrap p-value + vacuous size-matching cap in analysis code
        self.write(
            "analysis/04_stats.py",
            "from sklearn.model_selection import KFold, GroupKFold\n"
            "rand = list(KFold(5).split(X))\n"
            "lco = list(GroupKFold(5).split(X, y, groups=g))\n"
            "train_cap = int(np.mean([len(t) for t, _ in lco]))\n"
            "p = float(np.mean(gap1 <= 0))\n",
        )
        # 2) Identical random vs sizematched RMSE + extreme kurtosis without outlier mention
        self.write(
            "results/metrics.json",
            json.dumps({
                "gbm": {
                    "rmse_random": {"mean": 1.578},
                    "rmse_random_sizematched": {"mean": 1.578},
                    "h1_ci": [0.12, 0.35],
                },
                "diag": {"kurtosis": 76.0, "skewness": 6.3},
            }),
        )
        # 3) Two hypotheses + wrong Holm bound (< 1/2000 instead of 2/2001) + p-value without CI in Results
        self.write("protocol/PROTOCOL.md", "# Protocol\n\nH1: gap > 0.\nH2: temporal gap > 0.\n\n## Deviations\n\nNone.\n")
        self.write(
            "manuscript/manuscript.md",
            "# T\n\n## Results\n\nFor H1, the Holm-adjusted bootstrap p-value was below 1/2000 (p = .001).\n",
        )
        # 4) Temporal split stopping at 2017 while processed data runs to 2023
        self.write("data/processed/panel.csv", "code,year,y\nA,2000,1.0\nA,2017,2.0\nA,2023,3.0\n")
        self.write("results/splits/forward_in_time.csv", "fold,split,group\n1,train,2000\n1,test,2017\n")

        rep = rosctl.check_stats_rigor(self.proj, strict_ci=True)
        joined = " | ".join(rep.blockers)
        self.assertIn("(k + 1) / (B + 1)", joined)
        self.assertIn("vacuous control", joined)
        self.assertIn("equals gbm.rmse_random_sizematched.mean", joined)
        self.assertIn("severe non-normality/outliers", joined)
        self.assertIn("below 1/2000 across 2 hypotheses", joined)
        self.assertIn("without effect sizes or uncertainty intervals", joined)
        self.assertIn("stop at 2017 while processed data extend to 2023", joined)

    def test_c123_cleaning_truth_blocks_dict_collision_and_row_count_mismatch(self):
        # Unguarded dict-comprehension join on CSV rows
        self.write(
            "analysis/01_clean.py",
            'table = {(r["Code"], int(r["Year"])): float(r["val"]) for r in rows if r["val"] != ""}\n',
        )
        self.write("data/raw/D1/raw.csv", "code,year,val\nA,2020,1\nB,2020,2\nC,2020,3\n")
        self.write("data/processed/panel.csv", "code,year,val\nA,2020,1\n")
        self.write(
            "ledgers/DATA_CLEANING_LOG.csv",
            "step,input_file,output_file,rule,rows_in,rows_out,script,notes\n"
            "read,data/raw/D1/raw.csv,data/processed/panel.csv,drop empty,99,2,analysis/01_clean.py,\n"
            "filter,joined,data/processed/panel.csv,,5,2,analysis/01_clean.py,\n",
        )
        rep = rosctl.check_cleaning_truth(self.proj)
        joined = " | ".join(rep.blockers)
        self.assertIn("silent key-collision risk", joined)
        self.assertIn("claims rows_in=99", joined)
        self.assertIn("breaks row-count chain", joined)
        self.assertIn("empty rule (silent drop)", joined)
        self.assertIn("final rows_out=2 does not match", joined)

    def test_c124_ledger_integrity_and_reference_completeness_block_duplicates_off_by_one_and_dangling_sources(self):
        self.write("refs/refs.bib", "@article{a2020,\n title={A},\n doi={10.1/a}\n}\n@article{orphan2021,\n title={B},\n doi={10.1/b}\n}\n")
        self.write("manuscript/manuscript.md", "# T\n\nIntro line two.\nReal cite [@a2020].\n")
        # Duplicate number_id
        self.write(
            "ledgers/NUMBER_PROVENANCE.csv",
            "number_id,value,manuscript_location,results_file,locator,script,notes\n"
            "auto1,1.2,manuscript/manuscript.md:3,results/m.json,$.a,analysis/m.py,\n"
            "auto1,2.3,manuscript/manuscript.md:4,results/m.json,$.b,analysis/m.py,\n",
        )
        # Off-by-one CLAIM_SUPPORT line (points to line 3, @a2020 is on line 4) + duplicate claim_id
        self.write(
            "ledgers/CLAIM_SUPPORT.csv",
            "claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\n"
            'c1,manuscript.md:3,claim,a2020,p. 1,"quote",supports,agent\n'
            'c1,manuscript.md:4,claim,a2020,p. 1,"quote",supports,agent\n',
        )
        lrep = rosctl.check_ledger_integrity(self.proj)
        ljoin = " | ".join(lrep.blockers)
        self.assertIn("duplicates number_id 'auto1'", ljoin)
        self.assertIn("duplicates claim_id 'c1'", ljoin)
        self.assertIn("does not occur on line 3", ljoin)

        # Dangling [Source:] in submission cover letter + empty References in exported DOCX + orphan bib entry
        self.write("submission/COVER_LETTER.md", "Dear Editor, result is 1.2 [Source: results/m.json].\n")
        docx = self.proj / "submission/out/manuscript.docx"
        docx.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(docx, "w") as zf:
            zf.writestr("word/document.xml", "<w:document><w:body><w:p>Body [Source: results/m.json] References</w:p></w:body></w:document>")
        rrep = rosctl.check_reference_completeness(self.proj, strict_unused_bib=True)
        rjoin = " | ".join(rrep.blockers)
        self.assertIn("orphan2021", rjoin)
        self.assertIn("dangling [Source: ...]", rjoin)
        self.assertIn("References section is empty", rjoin)


if __name__ == "__main__":
    unittest.main()
