"""Tests for the characterize helper. PDF and Excel cases need fitz and openpyxl, else they are skipped."""

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import tempfile
import unittest
import zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("characterize", os.path.join(HERE, "..", "bin", "characterize"))
c = importlib.util.module_from_spec(importlib.util.spec_from_loader("characterize", loader))
loader.exec_module(c)

try:
    import fitz
except ImportError:
    fitz = None
try:
    import openpyxl
except ImportError:
    openpyxl = None

JOB = "2026-01-02-price-lists"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.env_file = self.write("env.sh", "export AWS_ACCESS_KEY_ID=key\nAWS_SECRET_ACCESS_KEY=secret\nexport OTHER_SECRET=x\n")
        for name, value in (("PRIVATE", "private"), ("SHARED", "shared")):
            self.patch(name, os.path.join(self.tmp, value))
        self.patch("ENV_FILE", self.env_file)
        self.private, self.shared = c.job_dirs(JOB)

    def patch(self, name, value):
        patcher = mock.patch.object(c, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, path, text):
        path = os.path.join(self.tmp, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def run_quietly(self, function, *args, answer="yes"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                mock.patch("builtins.input", return_value=answer):
            try:
                result = function(*args)
            except SystemExit as e:
                result = "exit %s" % e.code
        return result, out.getvalue()


class Flow(Case):
    def started(self, answer="yes"):
        self.write("shared/%s/BRIEF.md" % JOB, "# Brief\nPrice lists")
        source = self.write("downloads/Real ehf.txt", "Real ehf. 12.345")
        with mock.patch.object(os, "execvpe") as run, mock.patch.object(os, "chdir"):
            result, text = self.run_quietly(c.start, JOB, [source], answer=answer)
        return run, result, text

    def test_new_makes_a_brief_that_must_be_filled_in(self):
        self.run_quietly(c.new, "price-lists")
        job = os.listdir(c.SHARED)[0]
        result, text = self.run_quietly(c.start, job, [self.env_file])
        self.assertEqual(result, "exit 2")
        self.assertIn("TODO", text)

    def test_the_session_is_on_bedrock_in_the_eu_with_only_the_aws_keys(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "a", "AWS_PROFILE": "p", "CLAUDE_CODE_X": "1", "GITHUB_TOKEN": "g"}):
            run, _, _ = self.started()
        _, command, env = run.call_args[0]
        self.assertEqual(env["CLAUDE_CODE_USE_BEDROCK"], "1")
        self.assertEqual((env["AWS_ACCESS_KEY_ID"], env["AWS_SECRET_ACCESS_KEY"]), ("key", "secret"))
        self.assertTrue(env["AWS_REGION"].startswith("eu-"))
        for name in ("ANTHROPIC_API_KEY", "AWS_PROFILE", "CLAUDE_CODE_X", "OTHER_SECRET", "GITHUB_TOKEN"):
            self.assertNotIn(name, env)
        models = [v for k, v in env.items() if k.startswith("ANTHROPIC_DEFAULT")] + [command[command.index("--model") + 1]]
        self.assertTrue(all(m.startswith("eu.") for m in models), models)
        settings = json.loads(command[command.index("--settings") + 1])
        self.assertTrue(all(m.startswith("eu.") for m in settings["availableModels"]))
        self.assertTrue(settings["enforceAvailableModels"])
        self.assertEqual(settings["sandbox"]["network"]["allowedDomains"], [])
        self.assertTrue(settings["sandbox"]["failIfUnavailable"])
        self.assertEqual({v["name"] for v in settings["sandbox"]["credentials"]["envVars"]}, set(c.AWS_KEYS))
        self.assertIn("~/", settings["sandbox"]["filesystem"]["denyRead"])
        self.assertIn("Edit(/%s/originals/**)" % self.private, settings["permissions"]["deny"])
        self.assertTrue(os.path.isdir(env["TMPDIR"]) and env["TMPDIR"].startswith(self.private))

    def test_start_fills_in_the_handoff_and_a_second_start_continues(self):
        self.started()
        handoff = c.read_text(os.path.join(self.private, "HANDOFF.md"))
        self.assertNotIn("{{", handoff)
        self.assertIn("leakcheck " + JOB, handoff)
        self.assertIn("delete " + JOB, handoff)
        self.assertEqual(os.stat(self.private).st_mode & 0o777, 0o700)
        with mock.patch.object(os, "execvpe") as run, mock.patch.object(os, "chdir"):
            self.run_quietly(c.start, JOB, [])
        self.assertIn("--continue", run.call_args[0][1])

    def test_no_to_the_question_sends_nothing_and_leaves_nothing(self):
        run, _, _ = self.started(answer="no")
        run.assert_not_called()
        self.assertFalse(os.path.exists(self.private))

    def test_release_hands_over_out_only(self):
        self.started()
        self.write("private/%s/out/copy.txt" % JOB, "Made-up hf.")
        self.write("private/%s/notes/terms.txt" % JOB, "Real ehf")
        self.patch("leakcheck", lambda job, out: 0)
        self.run_quietly(c.release, JOB, answer="no")
        self.assertFalse(os.path.exists(os.path.join(self.shared, "out-1")))
        self.run_quietly(c.release, JOB)
        self.assertEqual(sorted(os.listdir(self.shared)), ["BRIEF.md", "out-1"])
        self.run_quietly(c.release, JOB)
        self.assertIn("out-2", os.listdir(self.shared))
        self.assertEqual(os.listdir(os.path.join(self.shared, "out-1")), ["copy.txt"])
        c.shutil.rmtree(os.path.join(self.shared, "out-1"))
        self.run_quietly(c.release, JOB)
        self.assertIn("out-3", os.listdir(self.shared))
        self.assertEqual(os.listdir(c.PRIVATE), [JOB])

    def test_release_refuses_a_file_that_changed_during_the_look(self):
        self.started()
        self.write("private/%s/out/copy.txt" % JOB, "x")
        self.patch("leakcheck", lambda job, out: 0)

        def look(_question):
            folder = [d for d in os.listdir(c.PRIVATE) if d.startswith("release-")][0]
            self.write("private/%s/copy.txt" % folder, "changed")
            return True
        self.patch("confirm", look)
        self.assertEqual(self.run_quietly(c.release, JOB)[0], "exit 2")
        self.assertEqual(os.listdir(self.shared), ["BRIEF.md"])

    def test_release_refuses_a_link_to_an_original(self):
        self.started()
        os.symlink(os.path.join(self.private, "originals", "Real ehf.txt"), os.path.join(self.private, "out", "copy.txt"))
        result, text = self.run_quietly(c.release, JOB)
        self.assertEqual(result, "exit 2")
        self.assertIn("link", text)

    def test_release_stops_when_out_or_the_shared_folder_is_a_link_or_the_check_fails(self):
        self.started()
        self.write("private/%s/out/copy.txt" % JOB, "x")
        self.patch("leakcheck", mock.Mock(side_effect=lambda *a: c.die("did not finish")))
        self.assertEqual(self.run_quietly(c.release, JOB)[0], "exit 2")
        self.patch("leakcheck", lambda job, out: 0)
        out = os.path.join(self.private, "out")
        os.rename(out, out + "-real")
        os.symlink(os.path.join(self.private, "originals"), out)
        self.assertEqual(self.run_quietly(c.release, JOB)[0], "exit 2")
        os.remove(out)
        os.rename(out + "-real", out)
        os.rename(self.shared, self.shared + "-real")
        os.symlink(self.shared + "-real", self.shared)
        self.assertEqual(self.run_quietly(c.release, JOB)[0], "exit 2")
        self.assertEqual(os.listdir(self.shared + "-real"), ["BRIEF.md"])

    def test_start_refuses_a_linked_brief_and_names_that_differ_in_case_only(self):
        secret = self.write("secret.txt", "private")
        os.makedirs(self.shared)
        os.symlink(secret, os.path.join(self.shared, "BRIEF.md"))
        self.assertEqual(self.run_quietly(c.start, JOB, [secret])[0], "exit 2")
        os.remove(os.path.join(self.shared, "BRIEF.md"))
        self.write("shared/%s/BRIEF.md" % JOB, "x")
        two = [self.write("d1/Invoice.pdf", "1"), self.write("d2/invoice.pdf", "2")]
        self.assertEqual(self.run_quietly(c.start, JOB, two)[0], "exit 2")
        self.assertFalse(os.path.exists(self.private))

    def test_a_failed_copy_leaves_nothing(self):
        source = self.write("a.txt", "x")
        with mock.patch.object(c.shutil, "copy2", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            c.stage(JOB, [source], "brief")
        self.assertFalse(os.path.exists(self.private))

    def test_delete_keeps_the_released_copies(self):
        self.started()
        self.write("shared/%s/out/copy.txt" % JOB, "x")
        self.run_quietly(c.delete, JOB)
        self.assertFalse(os.path.exists(self.private))
        self.assertTrue(os.path.exists(os.path.join(self.shared, "out", "copy.txt")))

    def test_a_job_id_cannot_leave_the_folder(self):
        for job in ("..", "../x", "2026-01-02-a/../..", ""):
            self.assertEqual(self.run_quietly(c.delete, job)[0], "exit 2")


class Leaks(Case):
    def hits(self, original, copy, terms=()):
        a, b = self.write("a/original.txt", original), self.write("b/copy.txt", copy)
        return [(value, kind) for value, kind, _ in c.leaks([a], [b], list(terms), os.path.join(self.tmp, "b"))[0]]

    def test_the_same_number_written_in_another_way(self):
        for copy in ("1234.5", "1.234,50", "1 234,50", "1,234.50", "1234.5000000001"):
            self.assertEqual(self.hits("Price 1.234,50 kr", "x %s y" % copy), [("1.234,50", "number")], copy)
        self.assertEqual(self.hits("Price 1.234,50 kr", "1.235,50"), [])
        self.assertEqual(self.hits("15.900", "15900,00"), [("15.900", "number")])
        self.assertEqual(self.hits("1.234.567,00", "1234567"), [("1.234.567,00", "number")])
        self.assertEqual(self.hits("1.2.2026", "01.02.2026"), [])

    def test_years_and_short_numbers_are_left_out(self):
        self.assertEqual(self.hits("In 2026, 15% of 250", "In 2026, 15% of 250"), [])

    def test_ids_with_and_without_a_dash(self):
        self.assertEqual(self.hits("kt. 123456-7890", "1234567890"), [("123456-7890", "number")])

    def test_codes_and_emails(self):
        self.assertEqual(self.hits("Item AB-1234", "item ab 1234"), [("AB-1234", "code"), ("1234", "number")])
        for copy in ("AB12", "AB 12", "ab_12"):
            self.assertEqual(self.hits("Item AB-12", copy), [("AB-12", "code")], copy)
        self.assertEqual(self.hits("Item AB-12", "CAB123"), [])
        self.assertIn(("jon@real.is", "email"), self.hits("jon@real.is", "Mail: JON@real.is"))

    def test_terms_whatever_the_case_spacing_and_ending(self):
        self.assertEqual(self.hits("", "Samið við Steypustöðvarinnar", ["steypustöðv"]), [("steypustöðv", "term")])
        self.assertEqual(self.hits("", "R E A L T A K", ["Realtak"]), [("Realtak", "term")])
        self.assertEqual(self.hits("", "Jóns", ["Jón"]), [("Jón", "term")])
        self.assertEqual(self.hits("", "sjón", ["Jón"]), [])

    def test_a_number_in_the_name_of_the_original(self):
        a, b = self.write("a/invoice-443322.txt", "x"), self.write("b/copy.txt", "see 443322")
        self.assertEqual([h[0] for h in c.leaks([a], [b], [], self.tmp)[0]], ["443322"])

    def test_a_folder_that_cannot_be_read_stops_the_check(self):
        self.assertEqual(self.run_quietly(c.files_under, os.path.join(self.tmp, "missing"))[0], "exit 2")

    def test_a_term_in_the_file_name(self):
        a, b = self.write("a/o.txt", ""), self.write("b/realtak-1.txt", "x")
        self.assertEqual(len(c.leaks([a], [b], ["Realtak"], self.tmp)[0]), 1)
        b = self.write("b/Realtak/copy.txt", "x")
        self.assertEqual(len(c.leaks([a], [b], ["Realtak"], os.path.join(self.tmp, "b"))[0]), 1)

    def test_csv_columns_are_searched_one_by_one(self):
        a = self.write("a/o.csv", "id,price\n123456,75\n223456,80\n")
        b = self.write("b/c.csv", "id,price\n123456,95\n999999,10\n")
        self.assertEqual([h[0] for h in c.leaks([a], [b], [], self.tmp)[0]], ["123456"])

    def test_word_number_split_over_two_runs(self):
        copy = os.path.join(self.tmp, "copy.docx")
        with zipfile.ZipFile(copy, "w") as z:
            z.writestr("word/document.xml", "<w:p><w:r><w:t>Offer 123</w:t></w:r><w:r><w:t>456</w:t></w:r></w:p>")
        hits = c.leaks([self.write("o.txt", "123456")], [copy], [], self.tmp)[0]
        self.assertEqual([h[0] for h in hits], ["123456"])

    @unittest.skipUnless(openpyxl, "needs openpyxl")
    def test_excel_hidden_sheet_comment_and_metadata(self):
        book = openpyxl.Workbook()
        book.active["A1"] = 1234.5
        book.properties.creator = "Realtak ehf."
        sheet = book.create_sheet("Offer 443322")
        sheet.sheet_state = "hidden"
        sheet["A1"] = "Sundagarðar 99"
        sheet["A1"].comment = openpyxl.comments.Comment("ask Gunnhildur", "x")
        copy = os.path.join(self.tmp, "copy.xlsx")
        book.save(copy)
        original = self.write("o.txt", "1.234,50 and 443322")
        hits = c.leaks([original], [copy], ["Realtak", "Sundagarð", "Gunnhild"], self.tmp)[0]
        self.assertEqual({h[0] for h in hits}, {"1.234,50", "443322", "Realtak", "Sundagarð", "Gunnhild"})

    @unittest.skipUnless(fitz, "needs PyMuPDF")
    def test_pdf_text_metadata_and_a_page_without_text(self):
        doc = fitz.open()
        doc.new_page().insert_text((72, 72), "Total 98.765")
        doc.new_page()
        doc.set_metadata({"author": "Realtak ehf.", "subject": "Offer 443322"})
        doc.set_xml_metadata('<x:xmpmeta xmlns:x="adobe:ns:meta/"><a no="887766">554433</a></x:xmpmeta>')
        copy = os.path.join(self.tmp, "copy.pdf")
        doc.save(copy)
        hits, notes = c.leaks([self.write("o.txt", "98765 and 443322, 554433, 887766")], [copy], ["Realtak"], self.tmp)
        self.assertEqual({h[0] for h in hits}, {"98765", "443322", "554433", "887766", "Realtak"})
        self.assertIn(("copy.pdf", "no text layer on page 2"), notes)

    def test_leakcheck_says_when_names_were_not_searched_for(self):
        self.write("private/%s/originals/a.txt" % JOB, "x")
        self.write("private/%s/out/b.txt" % JOB, "y")
        with mock.patch.dict("sys.modules", {"fitz": mock.Mock()}):
            result, text = self.run_quietly(c.leakcheck, JOB)
        self.assertEqual(result, 0)
        self.assertIn("NAMES WERE NOT SEARCHED FOR", text)


if __name__ == "__main__":
    unittest.main()
