from fastapi import APIRouter
from pydantic import BaseModel

from app.auth.deps import CurrentUser
from app.graph.store import GraphFact, graph_stats, search_graph

router = APIRouter(prefix="/graph", tags=["graph"])


class GraphFactOut(BaseModel):
    source: str
    relation: str
    target: str
    filename: str
    page: int
    document_id: str

    @classmethod
    def from_fact(cls, f: GraphFact) -> "GraphFactOut":
        return cls(**f.__dict__)


@router.get("/stats")
def stats(user: CurrentUser):
    return graph_stats(user_rank_level=user.rank_level)


@router.get("/search", response_model=list[GraphFactOut])
def search(q: str, user: CurrentUser):
    facts = search_graph(q, user_rank_level=user.rank_level, limit=30)
    return [GraphFactOut.from_fact(f) for f in facts]
