import json
from io import BytesIO

import httpx
import pytest
from app.api.providers import get_provider_http_transport
from openpyxl import load_workbook


@pytest.mark.asyncio
async def test_import_review_snapshot_and_comparison(client, admin_headers):
    assert (await client.get("/api/v1/imports")).status_code == 401
    client.headers.update(admin_headers)
    url = "/api/v1/imports"
    rows = "问,答,参考答案,来源\nA,=1+1,=1+1,X\nB,错误,正确,Y\nC,未知,,Y\n,错误,,W"
    files = {"file": ("test.csv", rows.encode())}
    form = {
        "name": "问答",
        "mapping": json.dumps({"question": "问", "answer": "答", "reference": "参考答案"}),
    }
    preview = (await client.post(url, files=files, data=form)).json()["data"]
    assert preview["valid"] == 3 and "第 5 行" in preview["errors"][0]
    form.update(save="true", skip_invalid="true")
    assert (await client.post(url, files=files, data=form)).status_code == 400
    form.update(confirmed="true")
    ds = (await client.post(url, files=files, data=form)).json()["data"]["id"]
    assert (await client.get(url)).json()["data"][0]["reference"] == 2
    binary = (await client.get(f"{url}/{ds}/export")).content
    assert load_workbook(BytesIO(binary)).active["C2"].data_type == "s"
    check = await client.post(url, files={"file": ("test.xlsx", binary)})
    assert check.json()["data"]["valid"] == 3
    metric = (await client.post("/api/v1/metrics", json={"name": "一致", "kind": "exact"})).json()[
        "data"
    ]["code"]
    path = "/api/v1/evaluations"
    payload = {"name": "test", "dataset_id": ds, "weights": {metric: 1}}
    first = (await client.post(path, json=payload)).json()["data"]["id"]
    sample = (await client.get(f"{url}/{ds}")).json()["data"]["samples"][1]
    assert sample["extra"]["来源"] == "Y"
    sid = sample.pop("id")
    sample["answer"] = "正确"
    assert (await client.put(f"{url}/{ds}/{sid}", json=sample)).status_code == 400
    assert (await client.put(f"{url}/{ds}/{sid}?confirmed=true", json=sample)).status_code == 200
    second = (await client.post(path, json=payload)).json()["data"]["id"]
    report = (await client.get(f"{path}/{first}")).json()["data"]
    assert report["rate"] == 50 and report["counts"]["na"] == 1
    assert report["rows"][1]["sample"]["answer"] == "错误"
    comparison = (await client.get(f"{path}/{first}/compare/{second}")).json()["data"]
    assert comparison["changes"][1]["delta"] == 100
    assert (
        load_workbook(BytesIO((await client.get(f"{path}/{first}/export")).content)).active.max_row == 4
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["OPENAI_COMPATIBLE", "OLLAMA_LOCAL"])
async def test_models_retry_and_exclusion(client, admin_headers, app, kind):
    client.headers.update(admin_headers)
    calls = []

    def handler(req):
        body = json.loads(req.content)
        calls.append(body)
        if len(calls) <= 2:
            return httpx.Response(503)
        if kind == "OLLAMA_LOCAL":
            return httpx.Response(200, json={"answers": {"relevance": 0.8}})
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"relevance":{"score":80}}'}}]}
        )

    app.dependency_overrides[get_provider_http_transport] = lambda: httpx.MockTransport(handler)
    provider = {
        "provider_code": "demo",
        "provider_name": "demo",
        "default_model": "test",
        "provider_kind": kind,
        "endpoint_url": "http://testserver/judge",
        "auth_type": "NONE",
    }
    assert (await client.post("/api/v1/providers", json=provider)).status_code == 200
    ds = await client.post(
        "/api/v1/imports",
        files={"file": ("test.jsonl", b'{"question":"Q","answer":"A"}\n' * 2)},
        data={"save": "true", "confirmed": "true", "name": "test"},
    )
    payload = {
        "name": "demo",
        "dataset_id": ds.json()["data"]["id"],
        "weights": {"relevance": 1},
        "provider": "demo",
    }
    created = (await client.post("/api/v1/evaluations", json=payload)).json()["data"]
    path = f"/api/v1/evaluations/{created['id']}"
    result = (await client.get(path)).json()["data"]
    assert result["counts"] == {"failed": 1, "passed": 1} and result["rate"] == 100
    assert (await client.post(path + "/retry")).status_code == 200
    result = (await client.get(path)).json()["data"]
    assert result["counts"] == {"passed": 2} and len(calls) == 4 and result["done"] == 2


@pytest.mark.asyncio
async def test_stop_then_retry_only_failed_rows(client, admin_headers, app):
    import asyncio

    client.headers.update(admin_headers)
    pending = asyncio.Event()
    finish = asyncio.Event()
    calls = []

    async def handler(req):
        question = json.loads(req.content)["state"]["question"]
        calls.append(question)
        if question == "2" and calls.count("2") <= 2:
            return httpx.Response(500)
        if question == "3":
            pending.set()
            await finish.wait()
        return httpx.Response(200, json={"answers": {"relevance": 0.9}})

    app.dependency_overrides[get_provider_http_transport] = lambda: httpx.MockTransport(handler)
    ds = await client.post(
        "/api/v1/imports",
        files={"file": ("a.csv", b"question,answer\n1,A\n2,B\n3,C\n4,D")},
        data={"save": "true", "confirmed": "true", "name": "stop"},
    )
    path = "/api/v1/evaluations"
    launch = asyncio.create_task(
        client.post(
            path,
            json={
                "dataset_id": ds.json()["data"]["id"],
                "name": "stop",
                "weights": {"relevance": 1},
                "provider": "ollama_local_tev1",
            },
        )
    )
    try:
        await asyncio.wait_for(pending.wait(), 4)
        task_id = (await client.get(path)).json()["data"][0]["id"]
        url = f"{path}/{task_id}"
        assert (await client.post(url + "/stop")).status_code == 200
        assert (await client.post(url + "/retry")).status_code == 200
    finally:
        finish.set()
        await launch
    report = (await client.get(url)).json()["data"]
    assert report["status"] == "stopped" and report["done"] == 2
    assert report["counts"] == {"passed": 2, "pending": 2}
    assert calls == ["1", "2", "2", "3", "2"]


@pytest.mark.asyncio
async def test_version_guards_and_reordered_comparison(client, admin_headers):
    client.headers.update(admin_headers)
    metrics = "/api/v1/metrics"
    definition = {"name": "含关键词", "kind": "contains", "instructions": "yes"}
    metric = (await client.post(metrics, json=definition)).json()["data"]["code"]
    trial = await client.post(
        metrics + "/trial", json={"metric": definition, "sample": {"question": "Q", "answer": "yes"}}
    )
    assert trial.json()["data"]["score"] == 100
    paths = []
    for content in [b"Q1,yes\nQ2,no\nQ2,yes\nQ3,no", b"Q3,yes\nQ2,no\nQ1,no", b"Q3,yes"]:
        dataset = await client.post(
            "/api/v1/imports",
            files={"file": ("a.csv", b"question,answer\n" + content)},
            data={"save": "true", "confirmed": "true", "name": "check"},
        )
        task = await client.post(
            "/api/v1/evaluations",
            json={"dataset_id": dataset.json()["data"]["id"], "name": "test", "weights": {metric: 1}},
        )
        paths.append(str(task.json()["data"]["id"]))
        if len(paths) == 2:
            target = f"{metrics}?code={metric}&version=1"
            assert (
                await client.post(target, json={**definition, "instructions": "no"})
            ).status_code == 200
            assert (await client.post(target, json=definition)).status_code == 409
    compare = "/api/v1/evaluations/" + paths[0] + "/compare/"
    result = (await client.get(compare + paths[1])).json()["data"]
    assert result["excluded"] == [2, 1]
    assert [c["delta"] for c in result["changes"]] == [-100, 100]
    assert (await client.get(compare + paths[2])).status_code == 400
