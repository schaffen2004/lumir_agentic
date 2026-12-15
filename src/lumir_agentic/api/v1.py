#!/usr/bin/env python3
"""
API for LUMIR Agentic - Single file with main function
"""

import os
import sys
from typing import AsyncGenerator, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn
from dotenv import load_dotenv

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

# Load environment variables
load_dotenv()

from lumir_agentic.core.agent.node import save_history
from lumir_agentic.chat import ChatAgent
from lumir_agentic.core.agent.config import UserInfo

# Create FastAPI app
app = FastAPI(
    title="LUMIR Agentic API",
    description="API for LUMIR Agentic chat functionality",
    version="1.0.0"
)


class ChatRequest(BaseModel):
    """Request model for chat endpoint"""
    user_id: str
    user_name: str
    session_id: str
    question: str
    language: str = "vietnamese"
    history: Optional[list] = None


class ChatResponse(BaseModel):
    """Response model for non-streaming chat endpoint"""
    response: str
    session_id: str
    user_id: str


@app.post("/chat/stream")
async def chat_stream_endpoint(request: ChatRequest):
    """
    Streaming chat endpoint that returns response in chunks

    Args:
        request: ChatRequest containing user info and question

    Returns:
        StreamingResponse with chat response chunks
    """

    # Get configuration from environment
    model_name = os.getenv("MODEL_NAME", "gpt-3.5-turbo")
    api_key = os.getenv("API_KEY")
    base_url = os.getenv("BASE_URL")

    if not api_key:
        raise HTTPException(status_code=500, detail="API_KEY not configured")

    # Create user info
    user_info = UserInfo(
        user_id=request.user_id,
        full_user_name=request.user_name,
        session_id=request.session_id
    )

    async def generate_response() -> AsyncGenerator[str, None]:
        """Generate streaming response"""
        try:
            # Initialize ChatAgent
            agent = ChatAgent(
                model_name=model_name,
                api_key=api_key,
                base_url=base_url,
                user_info=user_info
            )

            # Stream response chunk by chunk
            full_response = ""
            async for chunk in agent.run_stream(
                users_question=request.question,
                history=request.history or [],
                user_profile={
                    "Name": request.user_name,
                    "user_id": request.user_id,
                    "session_id": request.session_id
                },
                language=request.language
            ):
                yield chunk
                full_response += chunk

            # Save conversation history after streaming completes
            try:
                await save_history(
                    user_info.user_id,
                    user_info.session_id,
                    user_message=request.question,
                    assistant_message=full_response
                )
            except Exception as e:
                # Log error but don't break the stream
                print(f"Error saving history: {str(e)}")

        except Exception as e:
            yield f"Error: {str(e)}"

    return StreamingResponse(
        generate_response(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Session-ID": request.session_id,
            "X-User-ID": request.user_id
        }
    )


@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Non-streaming chat endpoint that returns complete response

    Args:
        request: ChatRequest containing user info and question

    Returns:
        ChatResponse with complete response
    """

    # Get configuration from environment
    model_name = os.getenv("MODEL_NAME", "gpt-3.5-turbo")
    api_key = os.getenv("API_KEY")
    base_url = os.getenv("BASE_URL")

    if not api_key:
        raise HTTPException(status_code=500, detail="API_KEY not configured")

    # Create user info
    user_info = UserInfo(
        user_id=request.user_id,
        full_user_name=request.user_name,
        session_id=request.session_id
    )

    try:
        # Initialize ChatAgent
        agent = ChatAgent(
            model_name=model_name,
            api_key=api_key,
            base_url=base_url,
            user_info=user_info
        )

        # Get complete response
        full_response = ""
        async for chunk in agent.run_stream(
            users_question=request.question,
            history=request.history or [],
            user_profile={
                "Name": request.user_name,
                "user_id": request.user_id,
                "session_id": request.session_id
            },
            language=request.language
        ):
            full_response += chunk

        # Save conversation history
        try:
            await save_history(
                user_info.user_id,
                user_info.session_id,
                user_message=request.question,
                assistant_message=full_response
            )
        except Exception as e:
            # Log error but don't fail the request
            print(f"Error saving history: {str(e)}")

        return ChatResponse(
            response=full_response,
            session_id=request.session_id,
            user_id=request.user_id
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))





def main():
    """Main function to run the API server"""
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=False
    )


if __name__ == "__main__":
    main()