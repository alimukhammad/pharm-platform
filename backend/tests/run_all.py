"""Dependency-light regression runner for legacy function tests and Sprint 04 unittest suite."""
import os
os.environ["APP_MODE"]="test"
import importlib
import inspect
import unittest
from pathlib import Path
suite=unittest.TestSuite()
for p in sorted(Path(__file__).parent.glob('test_*.py')):
    module=importlib.import_module(p.stem)
    for name,func in inspect.getmembers(module,inspect.isfunction):
        if name.startswith('test_'): suite.addTest(unittest.FunctionTestCase(func))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
r=unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not r.wasSuccessful())
