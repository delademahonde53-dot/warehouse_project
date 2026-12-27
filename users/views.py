from django.contrib.auth import login
from django.contrib.auth.models import Group, User
from django.shortcuts import redirect, render
from .forms import RegisterForm


def register(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = User.objects.create_user(
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password1"],
                email=form.cleaned_data["email"],
            )
            group, _ = Group.objects.get_or_create(name="Warehouse")
            user.groups.add(group)
            login(request, user)
            return redirect("product_list")
    else:
        form = RegisterForm()
    return render(request, "users/register.html", {"form": form})