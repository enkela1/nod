from activities.models import Activity 
from groups.models import Group
from accounts.models import User
from .models import Embedding
from functools import lru_cache
import hashlib

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
    
def build_activity_text(activity: Activity):
    tag_names = activity.tags.order_by("name").values_list("name", flat=True)
    tags_text = ", ".join(tag_names)

    return f"{tags_text} Description: {activity.description} Title: {activity.title}"

def build_group_text(group: Group): 
    tag_names = group.tags.order_by("name").values_list("name", flat=True)
    tags_text = ", ".join(tag_names)

    return f"{tags_text} Description: {group.description} Title: {group.name}"


def build_user_text(user: User): 
    tag_names = user.tags.order_by("name").values_list("name", flat=True)
    tags_text = ", ".join(tag_names)
    
    user_text = f"Perfect Sunday: {user.sunday_text}. Looking For: {user.looking_for_text}. Bio {user.bio}. Tags: {tags_text}"

    return user_text

@lru_cache(maxsize=1)
def _get_model(): 
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)

def embed(text: str) -> list[float]: 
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


def update_group_embedding(group: Group, *, force=False): 
    text = build_group_text(group)
    source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    old_embedding = Embedding.objects.filter(group=group).first()
    if(not force and old_embedding is not None 
           and old_embedding.source_hash == source_hash
           and old_embedding.model_name == MODEL_NAME): 
            return old_embedding
    embedding = old_embedding if old_embedding is not None else Embedding(group=group)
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


def rank_groups(user, queryset):
    return _rank_by_embedding(user, queryset)


def rank_users(user, queryset):
    return _rank_by_embedding(user, queryset.exclude(pk=user.pk))
