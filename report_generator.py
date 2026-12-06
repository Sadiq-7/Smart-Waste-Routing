"""
Document Report Generator crafting DOCX reports using python-docx.
"""

import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

class ReportGenerator:
    @staticmethod
    def generate_docx(metrics: dict, output_filepath: str):
        doc = Document()

        # Page Margins
        sections = doc.sections
        for section in sections:
            section.top_margin = Inches(0.8)
            section.bottom_margin = Inches(0.8)
            section.left_margin = Inches(0.8)
            section.right_margin = Inches(0.8)

        # Header Title
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_title = p_title.add_run("Municipal Solid Waste Smart Routing Report")
        run_title.font.name = 'Calibri'
        run_title.font.size = Pt(22)
        run_title.font.bold = True
        run_title.font.color.rgb = RGBColor(27, 54, 93)

        p_sub = doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_sub = p_sub.add_run("Digital Twin Simulation & OR-Tools Route Optimization")
        run_sub.font.size = Pt(12)
        run_sub.font.italic = True
        run_sub.font.color.rgb = RGBColor(100, 100, 100)

        doc.add_paragraph()

        # Section 1: Executive Overview
        doc.add_heading("1. Executive Overview", level=1)
        doc.add_paragraph(
            "This document presents the operational results of the Smart Waste Management Digital Twin "
            "for the Koramangala municipal sector. By combining real-time fill level forecasting with "
            "Google OR-Tools route optimization, the dynamic dispatch system minimizes unnecessary collection visits."
        )

        # Section 2: Summary Comparison Table
        doc.add_heading("2. System Performance Comparison", level=1)
        table = doc.add_table(rows=6, cols=3)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = 'Light Shading Accent 1'

        headers = ["Metric", "Traditional Routing", "Smart Dynamic Routing"]
        for i, h in enumerate(headers):
            cell = table.cell(0, i)
            cell.text = h
            cell.paragraphs[0].runs[0].font.bold = True

        data = [
            ("Bins Visited", f"{metrics['trad_bins']} bins (100%)", f"{metrics['smart_bins']} bins ({metrics['collection_pct']}%)"),
            ("Total Distance", f"{metrics['trad_dist']} km", f"{metrics['smart_dist']} km"),
            ("Fuel Consumption", f"{metrics['trad_fuel']} L", f"{metrics['smart_fuel']} L"),
            ("Operational Cost", f"₹{metrics['trad_cost']:.2f}", f"₹{metrics['smart_cost']:.2f}"),
            ("CO₂ Emissions", f"{metrics['trad_co2']} kg", f"{metrics['smart_co2']} kg")
        ]

        for row_idx, row_data in enumerate(data, start=1):
            for col_idx, text in enumerate(row_data):
                table.cell(row_idx, col_idx).text = text

        doc.add_paragraph()

        # Section 3: Optimization Savings
        doc.add_heading("3. Total Operational Savings", level=1)
        p_sav = doc.add_paragraph()
        p_sav.add_run(f"• Distance Saved: ").bold = True
        p_sav.add_run(f"{metrics['saved_dist']} km ({metrics['pct_dist_saved']}% reduction)\n")
        p_sav.add_run(f"• Fuel Saved: ").bold = True
        p_sav.add_run(f"{metrics['saved_fuel']} L\n")
        p_sav.add_run(f"• Financial Cost Saved: ").bold = True
        p_sav.add_run(f"₹{metrics['saved_cost']:.2f}\n")
        p_sav.add_run(f"• Carbon Footprint Reduction: ").bold = True
        p_sav.add_run(f"{metrics['saved_co2']} kg CO₂\n")

        # Section 4: System Architecture Components
        doc.add_heading("4. Integrated AI & GIS Modules", level=1)
        arch_table = doc.add_table(rows=5, cols=2)
        arch_table.style = 'Table Grid'
        
        arch_data = [
            ("Digital Twin Engine", "Simulates waste generation based on land-use zoning and diurnal peaks."),
            ("GIS Street Network", "Extracts OpenStreetMap road graphs and computes exact shortest paths."),
            ("OR-Tools TSP Solver", "Calculates optimal vehicle trajectories using path cheapest arc heuristics."),
            ("Dashboard Module", "Generates interactive spatial visualizations of collection routes.")
        ]

        arch_table.cell(0, 0).text = "Component"
        arch_table.cell(0, 1).text = "Functional Scope"
        for i in range(2):
            arch_table.cell(0, i).paragraphs[0].runs[0].font.bold = True

        for r_idx, (comp, desc) in enumerate(arch_data, start=1):
            arch_table.cell(r_idx, 0).text = comp
            arch_table.cell(r_idx, 1).text = desc

        doc.add_paragraph()
        
        # Section 5: Conclusion
        doc.add_heading("5. Conclusion", level=1)
        doc.add_paragraph(
            "The implementation of the Smart Waste Routing System leads to substantial efficiency gains across "
            "municipal fleet operations. Transitioning from fixed traditional routes to fill-level triggered dynamic "
            "routing optimizes vehicle utilization, reduces fuel consumption, and cuts carbon emissions."
        )

        doc.save(output_filepath)
        print(f"[Report] DOCX report generated successfully: {output_filepath}")