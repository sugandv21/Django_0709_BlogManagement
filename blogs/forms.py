from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model
from .models import Post, Comment, Category

User = get_user_model()

class PostForm(forms.ModelForm):
    # text field for entering new categories (comma-separated)
    new_category = forms.CharField(
        required=False,
        label="Add categories",
        help_text="Enter new categories, comma-separated (e.g. Django, Tips).",
        widget=forms.TextInput(attrs={'placeholder': 'Add new categories, comma-separated'})
    )

    class Meta:
        model = Post
        fields = ['title', 'content', 'image', 'categories', 'published', 'new_category']
        widgets = {
            'categories': forms.CheckboxSelectMultiple(),
            'content': forms.Textarea(attrs={'rows': 8}),
        }

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True, help_text="Required. Enter a valid email address.")

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("A user with that email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class BlogSearchForm(forms.Form):
    q = forms.CharField(required=False, label='Search',
                        widget=forms.TextInput(attrs={'placeholder': 'Search blogs...'}))
    category = forms.CharField(required=False, widget=forms.HiddenInput())

class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['text']
        widgets = {
            'text': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Write your comment...'})
        }
