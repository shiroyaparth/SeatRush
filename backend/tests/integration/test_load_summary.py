from loadtest.summarize import summarize

def test_summary_reports_the_median_of_three_runs(tmp_path):
    header = "Name,Request Count,Failure Count,Requests/s,Failures/s,95%\n"
    for run, rps in enumerate([100, 300, 200], start=1):
        rows = "".join(f"{name},1000,10,{rps},1,{rps * 2}\n"
                       for name in ("list sections", "hold", "pay", "Aggregated"))
        (tmp_path / f"after-run{run}_stats.csv").write_text(header + rows)
    assert summarize(tmp_path, "after") == {
        "Successful req/s": 199, "Failed %": 1.0,
        "List p95 ms": 400, "Hold p95 ms": 400, "Pay p95 ms": 400}