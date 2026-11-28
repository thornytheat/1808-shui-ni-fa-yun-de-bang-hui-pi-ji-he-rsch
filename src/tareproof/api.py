from functools import lru_cache
from pathlib import Path
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .workflow import Session,tare_DEFAULT_INPUT,tare_DEFAULT_CLOCK
from .profile import tare_TITLE,tare_ROLE,tare_DOCUMENT,tare_OUTCOME,tare_UNIT,tare_ACTION,tare_HOLD,tare_BASE_CAPACITY,tare_CAPACITY_LABEL,tare_AREA_NAMES,tare_BRIEF
from .weigh_revisions.service import tare_ReceiptStore, tare_export_plan, tare_verify_receipt_chain, tare_signed_batch_totals, tare_signed_review_queue
from .weigh_revisions.contracts import tare_ReplayConflict, tare_StalePlan
from .label_review.contracts import tare_LabelCorrection
from datetime import datetime

app = FastAPI(title=tare_TITLE,description=tare_BRIEF,version='1.0.0')
tare_WEB = Path(__file__).with_name('web')
app.mount('/assets',StaticFiles(directory=tare_WEB),name='assets')

class tare_Scenario(BaseModel):
    capacity: int = Field(default=tare_BASE_CAPACITY, strict=True, ge=0, le=5000)
    unavailable: list[str] = Field(default_factory=list, max_length=3)

class tare_Issue(tare_Scenario):
    fingerprint: str = Field(min_length=64,max_length=64)
    key: str = Field(min_length=4,max_length=96)
    operator: str = Field(min_length=1,max_length=64)
    expected_revision: int = Field(ge=0)

class tare_CorrectionItem(BaseModel):
    reference: str = Field(min_length=1,max_length=48)
    corrected_target: float = Field(ge=0.0,le=1.0)
    received: str

class tare_LabelReviewRequest(BaseModel):
    corrections: list[tare_CorrectionItem] = Field(min_length=1,max_length=200)
    retrain_budget: int = Field(default=12,ge=0,le=10000)
    capacity: int = Field(default=tare_BASE_CAPACITY,ge=0,le=5000)
    signed_revision: int | None = Field(default=None,ge=1)

@lru_cache(maxsize=3)
def tare_from_disk(source,clock,source_mtime,clock_mtime):
    return Session(source,clock)


def current():
    try:
        source = Path(os.environ.get('BATCH_SOURCE',tare_DEFAULT_INPUT))
        clock = Path(os.environ.get('BATCH_CLOCK',tare_DEFAULT_CLOCK))
        return tare_from_disk(source,clock,source.stat().st_mtime_ns,clock.stat().st_mtime_ns)
    except (OSError,ValueError) as tare_error:
        raise HTTPException(status_code=422,detail=str(tare_error)) from tare_error


def tare_storage():
    tare_destination = Path(os.environ.get('DECISION_LOG','state/receipts.db'))
    tare_destination.parent.mkdir(parents=True,exist_ok=True)
    return tare_ReceiptStore(tare_destination)


def tare_preview(session,scenario):
    try:
        return session.document(scenario.capacity,scenario.unavailable)
    except ValueError as tare_error:
        raise HTTPException(status_code=422,detail=str(tare_error)) from tare_error

@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def tare_workbench():
    return (tare_WEB/'index.html').read_text(encoding='utf-8')

@app.get('/health')
def tare_health():
    return {'status':'ok','project':'tareproof'}

@app.get('/api/catalog')
def tare_catalog():
    return {'title':tare_TITLE,'role':tare_ROLE,'document':tare_DOCUMENT,'outcome':tare_OUTCOME,'unit':tare_UNIT,'action':tare_ACTION,
            'hold':tare_HOLD,'capacity':tare_BASE_CAPACITY,'capacity_label':tare_CAPACITY_LABEL,'areas':tare_AREA_NAMES,'brief':tare_BRIEF}

@app.get('/api/plan')
def tare_active_plan():
    report = current().document()
    tare_latest = tare_storage().latest()
    return {'report':report,'revision':tare_latest.revision if tare_latest else 0}

@app.post('/api/preview')
def scenario(request:tare_Scenario):
    session = current()
    return {'report':tare_preview(session,request),'comparison':session.difference(request.capacity,request.unavailable)}

@app.get('/api/records/{reference}')
def tare_record(reference:str):
    try:
        return current().explain(reference)
    except KeyError as tare_error:
        raise HTTPException(status_code=404,detail='本批没有该单据') from tare_error

@app.get('/api/evidence')
def tare_evidence():
    return current().evidence()

@app.get('/api/diagnostics')
def tare_diagnostics():
    return current().diagnostics()

@app.get('/api/rejections')
def tare_rejections():
    return {'rows':current().rejection_manifest()}

@app.get('/api/export')
def tare_file_export(capacity:Annotated[int,Query(ge=0,le=5000)]=tare_BASE_CAPACITY,
                unavailable:Annotated[list[str] | None,Query()]=None):
    try:
        key,plan,_ = current().preview(capacity,unavailable or ())
    except ValueError as tare_error:
        raise HTTPException(status_code=422,detail=str(tare_error)) from tare_error
    tare_file = tare_export_plan(plan,key)
    return Response(tare_file.contents,media_type='text/csv; charset=utf-8',headers={
        'Content-Disposition':f'attachment; filename="{tare_file.filename}"','X-Content-SHA256':tare_file.sha256})

@app.post('/api/issue')
def tare_issue(request:tare_Issue):
    report = tare_preview(current(),request)
    if report['fingerprint']!=request.fingerprint:
        raise HTTPException(status_code=409,detail='预览已变更，请重算后签发')
    try:
        tare_entry,tare_created = tare_storage().publish(request.key,request.operator,request.expected_revision,report)
    except (tare_StalePlan,tare_ReplayConflict) as tare_error:
        raise HTTPException(status_code=409,detail=str(tare_error)) from tare_error
    except ValueError as tare_error:
        raise HTTPException(status_code=422,detail=str(tare_error)) from tare_error
    return JSONResponse(tare_entry.public(),status_code=201 if tare_created else 200)

@app.get('/api/issued')
def tare_signed_index():
    tare_book = tare_storage()
    return {'history':tare_book.timeline(),'integrity':tare_verify_receipt_chain(tare_book)}

@app.get('/api/issued/{revision}/review')
def tare_signed_review(revision:int):
    tare_tasks=tare_signed_review_queue(tare_storage(),revision)
    if tare_tasks is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return {'review':tare_tasks}

@app.get('/api/issued/{revision}/totals')
def tare_signed_totals(revision:int):
    tare_result=tare_signed_batch_totals(tare_storage(),revision)
    if tare_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return tare_result

@app.get('/api/issued/{revision}')
def tare_signed_revision(revision:int):
    tare_result=tare_storage().revision(revision)
    if tare_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return tare_result.public()

@app.post('/api/label-review')
def tare_label_review(request:tare_LabelReviewRequest):
    session = current()
    try:
        corrections = tuple(tare_LabelCorrection(item.reference, item.corrected_target,
                                                 datetime.fromisoformat(item.received))
                            for item in request.corrections)
        signed_queue = None
        if request.signed_revision is not None:
            receipt = tare_storage().revision(request.signed_revision)
            if receipt is None:
                raise HTTPException(status_code=404,detail='签发版本不存在')
            signed_queue = session.plan_from_signed(receipt)
        outcome = session.review_mislabels(corrections, retrain_budget=request.retrain_budget,
                                           capacity=request.capacity, signed_queue=signed_queue)
    except ValueError as tare_error:
        raise HTTPException(status_code=422,detail=str(tare_error)) from tare_error
    return outcome.public()
