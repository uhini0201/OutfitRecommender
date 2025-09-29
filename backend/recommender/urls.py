# backend/recommender/urls.py
from django.urls import path
from .views import chat_recommend, reset_session # import both
from .v2_endpoints.views import chat_recommend_v2

urlpatterns = [
    # path("recommend/", recommend_api),           # GET for text-based search
    # path("recommend_image/", recommend_image_api),
    path("chat_recommend/", chat_recommend_v2),
    path("reset_session/", reset_session),
  # POST for image-based search
]
