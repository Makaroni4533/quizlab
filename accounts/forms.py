from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class SignUpForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("username", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = "Буквы, цифры и символы @ . + - _"
        self.fields["password1"].help_text = (
            "Не менее 8 символов. Не используйте только цифры или распространённые пароли."
        )
        self.fields["password2"].help_text = "Введите тот же пароль ещё раз."
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
