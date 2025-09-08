from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, FormView
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from .models import Post, Comment, Category
from .forms import CommentForm, BlogSearchForm, CustomUserCreationForm
from django.core.paginator import Paginator
from django.db.models import Q
from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.conf import settings
from django.db import transaction
from .forms import PostForm
from .models import Category

class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    template_name = 'blogs/post_form.html'

    def form_valid(self, form):
        # save post and many-to-many categories in a safe transaction
        with transaction.atomic():
            post = form.save(commit=False)
            post.author = self.request.user
            post.save()
            form.save_m2m()  # save selected existing categories

            # process new_category input (comma-separated)
            new_cats = form.cleaned_data.get('new_category', '')
            if new_cats:
                names = [n.strip() for n in new_cats.split(',') if n.strip()]
                for name in names:
                    # get_or_create ensures duplicates are not created
                    cat, created = Category.objects.get_or_create(name__iexact=name, defaults={'name': name})
                    # Note: get_or_create with case-insensitive lookup: above uses name__iexact in filter,
                    # but since get_or_create doesn't accept lookup kwargs in some Django versions,
                    # we handle case-insensitive manually below if needed.
                    # safer fallback:
                    if not cat:
                        cat, created = Category.objects.get_or_create(name=name)
                    post.categories.add(cat)

        # optional: notify subscribers
        send_new_post_email(post)
        return redirect(post.get_absolute_url())


def register(request):
    """
    Register user: create account and log them in.
    Email is handled by the post_save signal (so we don't duplicate it here).
    """
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created successfully! A welcome email has been sent.")
            return redirect('blogs:list')   # change if your URL name differs
    else:
        form = CustomUserCreationForm()
    return render(request, 'blogs/registration/register.html', {'form': form})

class PostListView(ListView):
    model = Post
    template_name = 'blogs/post_list.html'
    context_object_name = 'posts'
    paginate_by = getattr(settings, 'BLOGS_PER_PAGE', 2)

    def get_queryset(self):
        qs = Post.objects.filter(published=True).select_related('author').prefetch_related('categories')
        q = self.request.GET.get('q') or ''
        cat = self.request.GET.get('category') or ''
        if q:
            qs = qs.filter(
                Q(title__icontains=q) |
                Q(content__icontains=q) |
                Q(author__username__icontains=q)
            )
        if cat:
            qs = qs.filter(categories__slug=cat)
        return qs.distinct()
    
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['search_form'] = BlogSearchForm(self.request.GET)
        ctx['categories'] = Category.objects.all()

        # preserve GET params (except page) so pagination links keep the current search/category
        params = self.request.GET.copy()
        if 'page' in params:
            params.pop('page')
        ctx['querystring'] = params.urlencode()

        # Build a friendly page window (avoid complex template logic)
        paginator = ctx.get('paginator')
        page_obj = ctx.get('page_obj')
        if paginator and page_obj:
            total = paginator.num_pages
            current = page_obj.number
            window = 3  # pages either side of current
            start = max(1, current - window)
            end = min(total, current + window)
            ctx['page_window'] = range(start, end + 1)
            ctx['show_first'] = (start > 1)
            ctx['show_last'] = (end < total)
            ctx['first_page'] = 1
            ctx['last_page'] = total
        else:
            ctx['page_window'] = []
            ctx['show_first'] = False
            ctx['show_last'] = False
            ctx['first_page'] = 1
            ctx['last_page'] = 1

        return ctx


        


class PostDetailView(DetailView):
    model = Post
    template_name = 'blogs/post_detail.html'
    context_object_name = 'post'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        post = self.object
        ctx['comments'] = post.comments.filter(active=True).select_related('user')
        ctx['comment_form'] = CommentForm()
        return ctx


class PostUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Post
    form_class = PostForm
    template_name = 'blogs/post_form.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def test_func(self):
        # only allow the author to update the post
        post = self.get_object()
        return post.author == self.request.user

    def form_valid(self, form):
        # Save post and handle many-to-many + new categories safely
        with transaction.atomic():
            post = form.save(commit=False)
            # author should not change, but ensure saved
            post.save()
            form.save_m2m()

            # handle comma-separated new_category input (if your PostForm has it)
            new_cats = form.cleaned_data.get('new_category', '')
            if new_cats:
                names = [n.strip() for n in new_cats.split(',') if n.strip()]
                for name in names:
                    existing = Category.objects.filter(name__iexact=name).first()
                    if existing:
                        post.categories.add(existing)
                    else:
                        # create new category and add
                        cat = Category.objects.create(name=name)
                        post.categories.add(cat)

        return redirect(post.get_absolute_url())

class PostDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Post
    template_name = 'blogs/post_confirm_delete.html'
    success_url = reverse_lazy('blogs:list')

    def test_func(self):
        post = self.get_object()
        return post.author == self.request.user


# Comment create
class AddCommentView(LoginRequiredMixin, CreateView):
    model = Comment
    form_class = CommentForm

    def form_valid(self, form):
        post = get_object_or_404(Post, slug=self.kwargs.get('slug'))
        form.instance.user = self.request.user
        form.instance.post = post
        return super().form_valid(form)

    def get_success_url(self):
        return self.object.post.get_absolute_url()

# Comment update/delete with permission: only comment owner
class CommentEditMixin(UserPassesTestMixin):
    def test_func(self):
        comment = self.get_object()
        return comment.user == self.request.user

class CommentUpdateView(LoginRequiredMixin, CommentEditMixin, UpdateView):
    model = Comment
    form_class = CommentForm
    template_name = 'blogs/comment_form.html'

    def get_success_url(self):
        return self.object.post.get_absolute_url()

class CommentDeleteView(LoginRequiredMixin, CommentEditMixin, DeleteView):
    model = Comment
    template_name = 'blogs/comment_confirm_delete.html'

    def get_success_url(self):
        # redirect back to the post
        return self.object.post.get_absolute_url()

# send email to subscribers 
# at top ensure EmailMultiAlternatives imported (see imports above)


def send_new_post_email(post):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    recipients = list(User.objects.filter(is_active=True).values_list('email', flat=True))
    recipients = [r for r in recipients if r]
    if not recipients:
        return

    subject = f"New blog posted: {post.title}"
    post_url = post.get_absolute_url()
    site = getattr(settings, 'SITE_DOMAIN', '')
    if site and post_url.startswith('/'):
        post_url = site.rstrip('/') + post_url

    text_content = f"A new post \"{post.title}\" was published.\n\nRead it at: {post_url}"
    html_content = f"<p>A new post <strong>{post.title}</strong> was published.</p><p><a href='{post_url}'>Read it</a></p>"

    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@example.com')
    msg = EmailMultiAlternatives(subject=subject, body=text_content, from_email=from_email, to=recipients)
    msg.attach_alternative(html_content, "text/html")
    msg.send(fail_silently=True)


