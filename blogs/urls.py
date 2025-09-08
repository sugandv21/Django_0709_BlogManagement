from django.urls import path
from .views import (
    PostListView, PostDetailView, PostCreateView, PostUpdateView, PostDeleteView,
    AddCommentView, CommentUpdateView, CommentDeleteView,
)

app_name = 'blogs'

urlpatterns = [
    path('', PostListView.as_view(), name='list'),
    path('post/add/', PostCreateView.as_view(), name='create'),
    path('post/<slug:slug>/', PostDetailView.as_view(), name='detail'),
    path('post/<slug:slug>/edit/', PostUpdateView.as_view(), name='edit'),
    path('post/<slug:slug>/delete/', PostDeleteView.as_view(), name='delete'),

    path('post/<slug:slug>/comment/add/', AddCommentView.as_view(), name='comment_add'),
    path('comment/<int:pk>/edit/', CommentUpdateView.as_view(), name='comment_edit'),
    path('comment/<int:pk>/delete/', CommentDeleteView.as_view(), name='comment_delete'),
]
