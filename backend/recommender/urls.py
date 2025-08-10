# backend/recommender/urls.py
from django.urls import path
from .views import recommend_api, recommend_image_api  # import both

urlpatterns = [
    path("recommend/", recommend_api),           # GET for text-based search
    path("recommend_image/", recommend_image_api),  # POST for image-based search
]
