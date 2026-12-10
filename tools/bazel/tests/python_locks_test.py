from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.bazel.ci.check_python_locks import HEADER, INCLUDE, HeaderError, header_command

LOCK = "src/example/requirements_lock.txt"


def lock_text(command):
    return f"{HEADER}\n#    {command}\nclick==8.1.8 \\\n"


class HeaderCommandTest(unittest.TestCase):
    def test_reads_sources_and_options(self):
        args, sources = header_command(LOCK, lock_text(
            "uv pip compile src/example/requirements.in src/other/requirements.in "
            f"--python-version=3.13 --generate-hashes --output-file={LOCK}"))
        self.assertEqual(sources, ["src/example/requirements.in", "src/other/requirements.in"])
        self.assertEqual(args[-1], f"--output-file={LOCK}")

    def test_rejects_option_value_without_equals(self):
        with self.assertRaisesRegex(HeaderError, "--python-version with `=`"):
            header_command(LOCK, lock_text(
                f"uv pip compile src/example/requirements.in --python-version 3.13 --output-file={LOCK}"))

    def test_rejects_options_renovate_does_not_run(self):
        for option in ("--no-emit-index-url", "--system-certs", "--upgrade"):
            with self.subTest(option=option), self.assertRaisesRegex(HeaderError, option):
                header_command(LOCK, lock_text(
                    f"uv pip compile src/example/requirements.in {option} --output-file={LOCK}"))

    def test_rejects_global_uv_option(self):
        with self.assertRaisesRegex(HeaderError, "not `uv pip compile`"):
            header_command(LOCK, lock_text(
                f"uv --system-certs pip compile src/example/requirements.in --output-file={LOCK}"))

    def test_rejects_other_output_file(self):
        with self.assertRaisesRegex(HeaderError, "not this lock's path"):
            header_command(LOCK, lock_text(
                "uv pip compile src/example/requirements.in --output-file=src/other/requirements_lock.txt"))

    def test_rejects_source_outside_repository(self):
        for source in ("/etc/requirements.in", "../outside/requirements.in"):
            with self.subTest(source=source), self.assertRaisesRegex(HeaderError, "outside the repository"):
                header_command(LOCK, lock_text(f"uv pip compile {source} --output-file={LOCK}"))

    def test_rejects_hand_written_lock(self):
        with self.assertRaisesRegex(HeaderError, "no `uv pip compile` header"):
            header_command(LOCK, "# Subset of another lock.\nclick==8.1.8 \\\n")


class IncludeTest(unittest.TestCase):
    def test_finds_include_lines(self):
        for line in ("-r ../other/requirements.in", "-c constraints.txt", "--requirement=x.in", "  --constraint x"):
            with self.subTest(line=line):
                self.assertTrue(INCLUDE.match(line))
        for line in ("requests==2.0", "# -r commented.in", "redis-dump-load @ https://example.com/x.tar.gz"):
            with self.subTest(line=line):
                self.assertFalse(INCLUDE.match(line))


if __name__ == "__main__":
    unittest.main()
