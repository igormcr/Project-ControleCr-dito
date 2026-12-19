"""Modelos de cartão de crédito e compras parceladas."""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q

from apps.core.utils import month_label

MAX_INSTALLMENTS = 360
CENT = Decimal("0.01")


class Card(models.Model):
    """Cartão de crédito pertencente a um usuário."""

    class Brand(models.TextChoices):
        VISA = "visa", "Visa"
        MASTERCARD = "master", "Mastercard"
        ELO = "elo", "Elo"
        AMEX = "amex", "American Express"
        OTHER = "outro", "Outro"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cards",
        verbose_name="usuário",
    )
    name = models.CharField("nome", max_length=60)
    brand = models.CharField(
        "bandeira", max_length=10, choices=Brand.choices, default=Brand.OTHER
    )
    last4 = models.CharField(
        "4 últimos dígitos",
        max_length=4,
        blank=True,
        validators=[RegexValidator(r"^\d{4}$", "Informe exatamente 4 dígitos numéricos.")],
    )
    credit_limit = models.DecimalField(
        "limite de crédito",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"), "O limite deve ser maior que zero.")],
    )
    closing_day = models.PositiveSmallIntegerField(
        "dia de fechamento",
        validators=[
            MinValueValidator(1, "Informe um dia entre 1 e 31."),
            MaxValueValidator(31, "Informe um dia entre 1 e 31."),
        ],
    )
    due_day = models.PositiveSmallIntegerField(
        "dia de vencimento",
        validators=[
            MinValueValidator(1, "Informe um dia entre 1 e 31."),
            MaxValueValidator(31, "Informe um dia entre 1 e 31."),
        ],
    )
    is_active = models.BooleanField("ativo", default=True)
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "cartão"
        verbose_name_plural = "cartões"
        ordering = ["name", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(closing_day__gte=1, closing_day__lte=31),
                name="card_closing_day_between_1_and_31",
            ),
            models.CheckConstraint(
                condition=Q(due_day__gte=1, due_day__lte=31),
                name="card_due_day_between_1_and_31",
            ),
            models.CheckConstraint(
                condition=Q(credit_limit__isnull=True) | Q(credit_limit__gt=0),
                name="card_credit_limit_positive_or_null",
            ),
        ]

    def __str__(self):
        if self.last4:
            return f"{self.name} •••• {self.last4}"
        return self.name


class Purchase(models.Model):
    """
    Compra parcelada.

    Não existe uma linha por parcela: o cronograma é derivado de
    total_amount, installments e first_installment_date (ver services.py).
    O campo first_installment_date representa o MÊS da primeira parcela e é
    normalizado para o dia 1º ao salvar.
    """

    class Category(models.TextChoices):
        FOOD = "alimentacao", "Alimentação"
        TRANSPORT = "transporte", "Transporte"
        HEALTH = "saude", "Saúde"
        LEISURE = "lazer", "Lazer"
        HOUSING = "moradia", "Moradia"
        EDUCATION = "educacao", "Educação"
        OTHER = "outros", "Outros"

    # Redundante em relação a card.user, mas facilita filtros de segurança.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="purchases",
        verbose_name="usuário",
    )
    card = models.ForeignKey(
        Card,
        on_delete=models.CASCADE,
        related_name="purchases",
        verbose_name="cartão",
    )
    description = models.CharField("descrição", max_length=120)
    total_amount = models.DecimalField(
        "valor total",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(CENT, "O valor total deve ser maior que zero.")],
    )
    installments = models.PositiveIntegerField(
        "parcelas",
        default=1,
        validators=[
            MinValueValidator(1, "Informe pelo menos 1 parcela."),
            MaxValueValidator(MAX_INSTALLMENTS, f"Informe no máximo {MAX_INSTALLMENTS} parcelas."),
        ],
    )
    first_installment_date = models.DateField(
        "mês da 1ª parcela",
        help_text="A data é normalizada para o dia 1º do mês.",
    )
    category = models.CharField(
        "categoria", max_length=20, choices=Category.choices, blank=True
    )
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "compra"
        verbose_name_plural = "compras"
        ordering = ["-first_installment_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(total_amount__gt=0),
                name="purchase_total_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(installments__gte=1, installments__lte=MAX_INSTALLMENTS),
                name="purchase_installments_between_1_and_360",
            ),
        ]

    def __str__(self):
        return self.description

    @property
    def first_installment_month_label(self) -> str:
        return month_label(self.first_installment_date.year, self.first_installment_date.month)

    def clean(self):
        super().clean()
        if (
            self.card_id
            and self.user_id
            and self.card.user_id != self.user_id
        ):
            raise ValidationError(
                {"card": "O cartão selecionado não pertence a este usuário."}
            )

    def save(self, *args, **kwargs):
        # O domínio trabalha com o mês de competência; guardamos sempre o dia 1º.
        if self.first_installment_date:
            self.first_installment_date = self.first_installment_date.replace(day=1)
        super().save(*args, **kwargs)
