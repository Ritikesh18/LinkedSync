"""
LinkedIn Automation Tool
Entry point — run this file with: python main.py
"""
import os
import sys

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui.app import LinkedInApp

if __name__ == "__main__":
    app = LinkedInApp()
    app.run()
