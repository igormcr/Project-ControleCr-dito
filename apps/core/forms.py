"""Formulários compartilhados: cadastro e campo monetário em padrão brasileiro."""
from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from apps.core.utils import normalize_money_input

User = get_user_model()


class MoneyField(forms.DecimalField):
    """
    Campo decimal que entende o formato brasileiro.

    Aceita '1.234,56', '1234,56', '1234.56' e 'R$ 1.234,56'. Na edição, exibe
    o valor como '1.234,56'. A validação (máximo de dígitos, casas decimais,
    valor mínimo) continua sendo a do DecimalField do Django.
    """

    widget = forms.TextInput

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("localize", False)
        super().__init__(*args, **kwargs)
        self.widget.attrs.setdefault("class", "form-control")
        self.widget.attrs.setdefault("inputmode", "decimal")
        self.widget.attrs.setdefault("autocomplete", "off")

    def prepare_value(self, value):
        if isinstance(value, Decimal):
            return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return super().prepare_value(value)

    def to_python(self, value):
        if isinstance(value, str):
            value = normalize_money_input(value)
        return super().to_python(value)


class LoginForm(AuthenticationForm):
    """Login com os campos no mesmo padrão visual dos demais formulários."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {
                "class": "form-control",
                "autocomplete": "username",
                "autocapitalize": "none",
                "autocorrect": "off",
                "spellcheck": "false",
                "placeholder": "Seu nome de usuário",
            }
        )
        self.fields["password"].widget.attrs.update(
            {
                "class": "form-control",
                "autocomplete": "current-password",
                "placeholder": "Sua senha",
            }
        )


class SignupForm(UserCreationForm):
    """Cadastro público usando o User padrão do Django e seus validadores de senha."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")
        labels = {
            "username": "Usuário",
            "email": "E-mail (opcional)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {
                "class": "form-control",
                "autocomplete": "username",
                "autofocus": True,
                "placeholder": "Escolha um nome de usuário",
            }
        )
        self.fields["email"].required = False
        self.fields["email"].widget.attrs.update(
            {
                "class": "form-control",
                "autocomplete": "email",
                "placeholder": "voce@exemplo.com",
            }
        )
        self.fields["password1"].label = "Senha"
        self.fields["password2"].label = "Confirmação de senha"
        for name in ("password1", "password2"):
            self.fields[name].widget.attrs.update({"class": "form-control"})
