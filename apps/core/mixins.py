"""Mixins reutilizáveis pelas views."""
from django.contrib.auth.mixins import LoginRequiredMixin


class OwnerQuerysetMixin(LoginRequiredMixin):
    """
    Exige autenticação e limita o queryset da view aos objetos do usuário logado.

    Toda view de cartões/compras herda deste mixin. Assim, um pk de outro
    usuário simplesmente não é encontrado (404), sem depender da view lembrar
    de filtrar.
    """

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)
