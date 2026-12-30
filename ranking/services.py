from activities.models import Activity 
from communities.models import Community
from accounts.models import User
from .models import Embedding
from functools import lru_cache
import hashlib
import math
import os
from pathlib import Path

WORKER_URL = os.environ.get("NOD_EMBEDDING_URL")
MODEL_NAME = ("@cf/baai/bge-small-en-v1.5" if WORKER_URL
              else "sentence-transformers/all-MiniLM-L6-v2")
    
def build_activity_text(activity: Activity):
    tag_names = activity.tags.order_by("name").values_list("name", flat=True)
    tags_text = ", ".join(tag_names)

    return f"{tags_text} Description: {activity.description} Title: {activity.title}"

def build_community_text(community: Community):
    tag_names = community.tags.order_by("name").values_list("name", flat=True)
    tags_text = ", ".join(tag_names)

    return f"{tags_text} Description: {community.description} Title: {community.name}"


def build_user_text(user: User): 
    tag_names = user.tags.order_by("name").values_list("name", flat=True)
    tags_text = ", ".join(tag_names)
    
    answers = " ".join(f"{a.get_prompt_display()} {a.answer}" for a in user.profile_answers.all())
    user_text = f"{answers} Bio {user.bio}. Tags: {tags_text}"

    return user_text

@lru_cache(maxsize=1)
def _get_model(): 
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)

def embed(text: str) -> list[float]: 
    if WORKER_URL:
        import requests

        token = (Path.home() / ".nod-embedding-token").read_text().strip()
        response = requests.post(WORKER_URL, json={"text": text[:8000]},
                                 headers={"Authorization": f"Bearer {token}"},
                                 timeout=30, allow_redirects=False)
        response.raise_for_status()
        payload = response.json()
        vector = payload["vector"]
        if payload["model"] != MODEL_NAME or len(vector) != 384:
            raise ValueError("Unexpected embedding model or vector size")
        norm = math.hypot(*vector)
        if not math.isfinite(norm) or not norm:
            raise ValueError("Invalid embedding vector")
        return [v / norm for v in vector]
    encoder = _get_model()
    return encoder.encode(text, normalize_embeddings=True).tolist()


def update_activity_embedding(activity: Activity, *, force=False): 
    text = build_activity_text(activity)
    source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    old_embedding = Embedding.objects.filter(activity=activity).first()
    if (not force and old_embedding is not None
            and old_embedding.source_hash == source_hash
            and old_embedding.model_name == MODEL_NAME):
        return old_embedding

    embedding = old_embedding if old_embedding is not None else Embedding(activity=activity)
    embedding.vector = embed(text)
    embedding.source_hash = source_hash
    embedding.model_name = MODEL_NAME
    embedding.save()
    return embedding

    
def update_user_embedding(user: User, *, force=False): 
    text = build_user_text(user)
    source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    old_embedding = Embedding.objects.filter(user=user).first()
    if(not force and old_embedding is not None 
       and old_embedding.source_hash == source_hash
       and old_embedding.model_name == MODEL_NAME): 
        return old_embedding
    embedding = old_embedding if old_embedding is not None else Embedding(user=user)
    embedding.vector = embed(text)
    embedding.source_hash = source_hash 
    embedding.model_name = MODEL_NAME
    embedding.save()
    return embedding


def update_community_embedding(community: Community, *, force=False):
    text = build_community_text(community)
    source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    old_embedding = Embedding.objects.filter(community=community).first()
    if(not force and old_embedding is not None 
           and old_embedding.source_hash == source_hash
           and old_embedding.model_name == MODEL_NAME): 
            return old_embedding
    embedding = old_embedding if old_embedding is not None else Embedding(community=community)
    embedding.vector = embed(text)
    embedding.source_hash = source_hash 
    embedding.model_name = MODEL_NAME
    embedding.save()
    return embedding

def cosine_score(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))



def _rank_by_embedding(user, queryset):
    user_embedding = update_user_embedding(user)
    candidates = queryset.filter(
        embedding__model_name=user_embedding.model_name,
    ).select_related("embedding")

    scored = []
    for candidate in candidates:
        score = cosine_score(user_embedding.vector, candidate.embedding.vector)
        scored.append((score, candidate))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored


def rank_activities(user, queryset):
    return _rank_by_embedding(user, queryset)


def rank_communities(user, queryset):
    return _rank_by_embedding(user, queryset)


def rank_users(user, queryset):
    return _rank_by_embedding(user, queryset.exclude(pk=user.pk))
