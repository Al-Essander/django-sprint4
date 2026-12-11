from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post


POSTS_PER_PAGE = 10


def post_queryset():
    return Post.objects.select_related(
        'category', 'location', 'author',
    ).annotate(
        comment_count=Count('comments'),
    ).order_by('-pub_date', '-pk')


def published_post_filter():
    return Q(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True,
    )


def get_published_posts():
    return post_queryset().filter(published_post_filter())


def get_visible_post(user, post_id):
    visibility = published_post_filter()
    if user.is_authenticated:
        visibility |= Q(author=user)
    return get_object_or_404(post_queryset().filter(visibility), pk=post_id)


def get_page(request, posts):
    return Paginator(posts, POSTS_PER_PAGE).get_page(request.GET.get('page'))


def index(request):
    return render(request, 'blog/index.html', {
        'page_obj': get_page(request, get_published_posts()),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    posts = get_published_posts().filter(category=category)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': get_page(request, posts),
    })


def profile(request, username):
    profile_user = get_object_or_404(get_user_model(), username=username)

    posts = post_queryset().filter(author=profile_user)
    if request.user != profile_user:
        posts = posts.filter(published_post_filter())

    return render(request, 'blog/profile.html', {
        'profile': profile_user,
        'page_obj': get_page(request, posts),
    })


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            profile_user = form.save()
            return redirect('blog:profile', username=profile_user.username)
    else:
        form = ProfileForm(instance=request.user)

    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = PostForm()

    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)

    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id=post_id)
    else:
        form = PostForm(instance=post)

    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)

    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')

    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


def render_post_detail(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


def post_detail(request, post_id):
    post = get_visible_post(request.user, post_id)
    return render_post_detail(request, post, CommentForm())


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_visible_post(request.user, post_id)
    form = CommentForm(request.POST)

    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)

    return render_post_detail(request, post, form)


@login_required
def edit_comment(request, post_id, comment_id):
    post = get_visible_post(request.user, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)

    if request.method == 'POST':
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id=post_id)
    else:
        form = CommentForm(instance=comment)

    return render(request, 'blog/comment.html', {
        'form': form,
        'comment': comment,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    post = get_visible_post(request.user, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)

    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)

    return render(request, 'blog/comment.html', {'comment': comment})