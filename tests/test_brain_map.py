import json
import unittest

from tools import brain_map


class VisualBrainTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nodes, cls.links = brain_map.collect()
        cls.outputs = brain_map.render(cls.nodes, cls.links)

    def test_every_vault_page_adr_and_skill_is_a_star(self):
        ids = {node["id"] for node in self.nodes}
        pages = {path.stem for path in brain_map.VAULT.rglob("*.md") if not path.relative_to(brain_map.VAULT).parts[0].startswith(".")}
        self.assertLessEqual(pages, ids)
        self.assertEqual(len([n for n in self.nodes if n["kind"] == "adr"]), len(list((brain_map.ROOT / "docs/adr").glob("*.md"))))
        self.assertEqual(len([n for n in self.nodes if n["kind"] == "skill"]), len(list((brain_map.ROOT / ".agents/skills").glob("*/SKILL.md"))))
        self.assertIn("req-FR-2", ids)

    def test_links_resolve(self):
        ids = {node["id"] for node in self.nodes}
        for link in self.links:
            self.assertIn(link["source"], ids)
            self.assertIn(link["target"], ids)
        self.assertIn(("retry-identity", "req-FR-2"), {(l["source"], l["target"]) for l in self.links})

    def test_canvas_is_valid_json_canvas(self):
        board = json.loads(self.outputs[brain_map.VAULT / "second-brain.canvas"])
        ids = {node["id"] for node in board["nodes"]}
        for node in board["nodes"]:
            self.assertIn(node["type"], ("file", "text"))
            if node["type"] == "file":
                self.assertTrue((brain_map.VAULT / node["file"]).is_file(), node["file"])
        for edge in board["edges"]:
            self.assertIn(edge["fromNode"], ids)
            self.assertIn(edge["toNode"], ids)

    def test_html_embeds_data_safely(self):
        html = self.outputs[brain_map.VAULT / "second-brain.html"]
        self.assertNotIn("/*__BRAIN_DATA__*/null", html)
        script = html.split("const DATA = ", 1)[1]
        self.assertNotIn("</script>", script.split("(() => {", 1)[0])
        self.assertIn('"retry-identity"', html)

    def test_generated_files_are_current(self):
        for path, text in self.outputs.items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, f"Run python tools/brain_map.py to refresh {path.name}")


if __name__ == "__main__":
    unittest.main()
