import shutil
import sys
import tempfile
import unittest
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parent.parent
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.commands.init_cmd import run_init
from desktop_spec.commands.new_req_cmd import run_new_req
from desktop_spec.commands.resolve_cmd import run_resolve
from desktop_spec.commands.sync_index_cmd import collect_active_requirements, run_sync_index
from desktop_spec.detector.version_extractor import extract_version


class TestConcurrentBacklog(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="dspec_w9c_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_mixed_creation_avoids_id_collisions_and_respects_per_file(self) -> None:
        run_init(target_dir=self.tmp_dir, ecosystem="avalonia", harness="antigravity")
        pending_file = self.tmp_dir / "docs" / "backlog" / "pending.md"

        # 001 en pending.md
        req1 = run_new_req(
            project_root=self.tmp_dir,
            title="Primer requerimiento en pending",
            module="core",
            impact="PATCH",
            fast_track=True,
        )
        self.assertEqual(req1, "REQ-DESK-CORE-001")
        pending_before_per_file = pending_file.read_text(encoding="utf-8")

        # 002 con per_file=True -> items/REQ-DESK-CORE-002.md sin tocar pending.md
        req2 = run_new_req(
            project_root=self.tmp_dir,
            title="Segundo requerimiento multi archivo",
            module="core",
            impact="MINOR",
            scope="ui-only",
            scaffold_specs=True,
            per_file=True,
        )
        self.assertEqual(req2, "REQ-DESK-CORE-002")
        self.assertEqual(pending_file.read_text(encoding="utf-8"), pending_before_per_file)

        item_file_2 = self.tmp_dir / "docs" / "backlog" / "items" / "REQ-DESK-CORE-002.md"
        self.assertTrue(item_file_2.is_file())
        self.assertIn("### [REQ-DESK-CORE-002]", item_file_2.read_text(encoding="utf-8"))
        self.assertTrue(
            (
                self.tmp_dir
                / "docs"
                / "functional"
                / "user-flows"
                / "UF-CORE-002-segundo-requerimiento-multi-archivo.md"
            ).is_file()
        )

        # 003 via backlog.mode: multi-file en .spec/config.yaml sin colisionar con 001 ni 002
        cfg_file = self.tmp_dir / ".spec" / "config.yaml"
        cfg_txt = cfg_file.read_text(encoding="utf-8")
        cfg_file.write_text(
            cfg_txt.rstrip() + "\nbacklog:\n  mode: multi-file\n",
            encoding="utf-8",
        )
        req3 = run_new_req(
            project_root=self.tmp_dir,
            title="Tercer requerimiento por config",
            module="core",
            impact="PATCH",
            fast_track=True,
        )
        self.assertEqual(req3, "REQ-DESK-CORE-003")
        self.assertEqual(pending_file.read_text(encoding="utf-8"), pending_before_per_file)
        self.assertTrue(
            (self.tmp_dir / "docs" / "backlog" / "items" / "REQ-DESK-CORE-003.md").is_file()
        )

    def test_sync_index_consolidates_pending_and_items_without_duplicates(self) -> None:
        run_init(target_dir=self.tmp_dir, ecosystem="avalonia", harness="antigravity")

        req1 = run_new_req(
            project_root=self.tmp_dir,
            title="Tarea en pending",
            module="core",
            impact="PATCH",
            fast_track=True,
        )
        req2 = run_new_req(
            project_root=self.tmp_dir,
            title="Tarea en items",
            module="core",
            impact="PATCH",
            fast_track=True,
            per_file=True,
        )
        self.assertEqual(req1, "REQ-DESK-CORE-001")
        self.assertEqual(req2, "REQ-DESK-CORE-002")

        items_dir = self.tmp_dir / "docs" / "backlog" / "items"
        # Archivos ignorados en items/
        (items_dir / "_template.md").write_text("### [REQ-DESK-CORE-999] Ignorado\n", encoding="utf-8")
        (items_dir / "index.md").write_text("### [REQ-DESK-CORE-998] Ignorado\n", encoding="utf-8")
        (items_dir / "README.md").write_text("### [REQ-DESK-CORE-997] Ignorado\n", encoding="utf-8")

        collected = collect_active_requirements(self.tmp_dir / "docs" / "backlog")
        item_entries = [item_path for _, item_path in collected if item_path is not None]
        self.assertEqual(len(item_entries), 1)
        self.assertEqual(item_entries[0].name, "REQ-DESK-CORE-002.md")
        self.assertGreaterEqual(len(collected), 2)

        synced_reqs, _, _ = run_sync_index(self.tmp_dir)
        self.assertEqual(synced_reqs, len(collected))

        idx_text = (self.tmp_dir / "docs" / "backlog" / "index.md").read_text(encoding="utf-8")
        self.assertIn("REQ-DESK-CORE-001", idx_text)
        self.assertIn("pending.md#", idx_text)
        self.assertIn("REQ-DESK-CORE-002", idx_text)
        self.assertIn("./items/REQ-DESK-CORE-002.md", idx_text)
        self.assertNotIn("REQ-DESK-CORE-999", idx_text)
        self.assertEqual(idx_text.count("[`REQ-DESK-CORE-002`]"), 1)

    def test_resolve_from_items_archives_deletes_file_syncs_and_bumps(self) -> None:
        csproj = self.tmp_dir / "App.csproj"
        csproj.write_text(
            "<Project><PropertyGroup><Version>0.1.0</Version></PropertyGroup></Project>\n",
            encoding="utf-8",
        )
        run_init(target_dir=self.tmp_dir, ecosystem="avalonia", harness="antigravity")

        req_id = run_new_req(
            project_root=self.tmp_dir,
            title="Resolver desde items con bump",
            module="core",
            impact="PATCH",
            target_version="v0.2.0",
            fast_track=True,
            per_file=True,
        )
        self.assertEqual(req_id, "REQ-DESK-CORE-001")

        item_file = self.tmp_dir / "docs" / "backlog" / "items" / "REQ-DESK-CORE-001.md"
        self.assertTrue(item_file.is_file())

        ok = run_resolve(self.tmp_dir, "REQ-DESK-CORE-001", auto_bump=True)
        self.assertTrue(ok)
        self.assertFalse(item_file.exists())

        changelog_txt = (self.tmp_dir / "docs" / "backlog" / "changelog.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("### [REQ-DESK-CORE-001] Resolver desde items con bump", changelog_txt)

        idx_txt = (self.tmp_dir / "docs" / "backlog" / "index.md").read_text(encoding="utf-8")
        self.assertNotIn("REQ-DESK-CORE-001", idx_txt)
        self.assertNotIn("./items/REQ-DESK-CORE-001.md", idx_txt)

        self.assertEqual(extract_version(csproj, "xml"), "0.2.0")


if __name__ == "__main__":
    unittest.main()
