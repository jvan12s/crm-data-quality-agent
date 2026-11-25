from backend.main import app
from backend.state import DataReportState, initial_state
from frontend.gradio_frontend import csv_path, user_request, import_file

def run_workflow() -> dict:
    state = DataReportState(initial_state)
    import_file(csv_path, user_request)
    initial_state.raw_data = csv_path
    initial_state.request = user_request
    result = app.invoke(state)
    return result
