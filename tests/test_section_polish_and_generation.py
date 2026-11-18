"""Tests for section-appropriate generation & Polish formatting (Title, Keywords, Abstract, Body)."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.section_generator import SectionGenerator


class TestSectionGenerationAndPolish(unittest.TestCase):

    def setUp(self):
        self.gen = SectionGenerator()
        self.cit_mgr = CitationManager([])
        self.profile = {
            "title": "Hybrid Quantum-Classical Graph Networks for Diabetic Retinopathy Grading",
            "topic": "Diabetic Retinopathy Grading with Quantum Graph Neural Networks",
            "domain": "Medical Image Analysis",
            "keywords": ["diabetic retinopathy", "quantum graph networks", "fundus imaging"],
            "problem_statement": "Cross-camera domain shift limits clinical triage.",
            "proposed_methodology": "Topological quantum graph pooling over retinal vasculature.",
            "experimental_status": "planned",
        }

    def test_polish_title_strips_bloated_paragraphs(self):
        """Polishing or generating Title must NEVER return multi-paragraph essays."""
        bloated_llm_output = (
            "Here is a polished title:\n"
            "# Topology-Aware Quantum Graph Neural Networks for Robust Diabetic Retinopathy Grading\n\n"
            "This title emphasizes the core methodological innovation of combining quantum computing "
            "with retinal vascular graph representations across heterogeneous clinical cameras."
        )
        section = {
            "section_id": "title",
            "section_order": 1,
            "section_title": "Title",
            "content": "# Hybrid Quantum-Classical Graph Networks for Diabetic Retinopathy Grading",
        }

        with patch.object(self.gen.evidence_collector, "collect_for_section", return_value=([], "")), \
             patch.object(self.gen, "_call_qwen", return_value=bloated_llm_output) as mock_llm:
            content, _ = self.gen.generate_section(
                manuscript_profile=self.profile,
                section=section,
                prior_context="",
                citation_manager=self.cit_mgr,
                action="improve_academic_writing",
            )

        self.assertTrue(content.startswith("# "))
        self.assertEqual(len(content.splitlines()), 1)
        self.assertLessEqual(len(content.split()), 25)
        # Ensure existing title & tight title prompt rules were sent to LLM
        _, user_prompt = mock_llm.call_args[0]
        self.assertIn("Return ONLY ONE concise, publication-grade academic title line", user_prompt)
        self.assertIn("EXISTING SECTION DRAFT TO REFINE / POLISH", user_prompt)

    def test_keywords_generation_stays_concise_single_line(self):
        """Generating or polishing Keywords must output ONLY comma-separated keywords."""
        noisy_llm_output = (
            "Keywords: Diabetic Retinopathy, Quantum Graph Neural Networks, Retinal Vasculature, Fundus Imaging\n\n"
            "These keywords capture the medical imaging and quantum learning intersection."
        )
        section = {
            "section_id": "keywords",
            "section_order": 3,
            "section_title": "Keywords",
            "content": "",
        }

        with patch.object(self.gen.evidence_collector, "collect_for_section", return_value=([], "")), \
             patch.object(self.gen, "_call_qwen", return_value=noisy_llm_output):
            content, _ = self.gen.generate_section(
                manuscript_profile=self.profile,
                section=section,
                prior_context="",
                citation_manager=self.cit_mgr,
                action="generate",
            )

        self.assertTrue(content.startswith("**Keywords:**"))
        self.assertEqual(len(content.splitlines()), 1)

    def test_abstract_receives_abstract_specific_prompt_instructions(self):
        """Generating Abstract passes single-paragraph 150-250 word rules tailored to topic."""
        section = {
            "section_id": "abstract",
            "section_order": 2,
            "section_title": "Abstract",
            "content": "",
        }
        with patch.object(self.gen.evidence_collector, "collect_for_section", return_value=([], "")), \
             patch.object(self.gen, "_call_qwen", return_value="Concise abstract text.") as mock_llm:
            content, _ = self.gen.generate_section(
                manuscript_profile=self.profile,
                section=section,
                prior_context="",
                citation_manager=self.cit_mgr,
                action="generate",
            )

        _, user_prompt = mock_llm.call_args[0]
        self.assertIn("self-contained academic Abstract paragraph", user_prompt)
        self.assertIn("150 to 250 words", user_prompt)
        self.assertEqual(content, "Concise abstract text.")


if __name__ == "__main__":
    unittest.main()
