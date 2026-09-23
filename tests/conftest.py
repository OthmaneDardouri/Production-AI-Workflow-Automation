import os

# Keep the test run from reading/writing a real budget_state.json
os.environ["BUDGET_STATE_FILE"] = ""
