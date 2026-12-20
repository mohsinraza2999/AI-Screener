from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.core.config import settings
from app.model.schemas import LLMModel, ParserType, ScreeningResponse
from app.services.get_data import DocumentParsingError
from app.services.llm.errors import LLMServiceError
from app.services.screening import ScreeningInputError

router = APIRouter()


@router.post("/screen-candidate", response_model=ScreeningResponse)
def screen_candidates(
    request: Request,
    api_key: Optional[str] = Form(None, max_length=500),
    llm: LLMModel = Form(LLMModel.GPT_4O_MINI),
    parser: ParserType = Form(ParserType.NLP),
    message: str = Form(..., min_length=1, max_length=settings.MAX_MESSAGE_CHARS),
    cv: List[UploadFile] = File(..., min_items=1, max_items=settings.MAX_CV_FILES),
) -> ScreeningResponse:
    if not message.strip():
        raise HTTPException(status_code=422, detail="Job description cannot be blank.")
    api_key = api_key.strip() if api_key else None
    if parser == ParserType.LLM and not api_key:
        raise HTTPException(
            status_code=422,
            detail="An API key is required when using LLM parsing.",
        )

    try:
        return request.app.state.screener.screen_candidates(
            message=message.strip(),
            parser=parser,
            api_key=api_key,
            llm_model=llm,
            files=cv,
        )
    except DocumentParsingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ScreeningInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
