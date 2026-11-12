from django.contrib import admin

from .models import CentroRiabilitazione, Ricovero, Specie, Trattamento


@admin.register(Specie)
class SpecieAdmin(admin.ModelAdmin):
    list_display = ("nome_comune", "nome_scientifico", "classe", "sensibile")
    list_filter = ("classe", "sensibile")
    search_fields = ("nome_comune", "nome_scientifico")


@admin.register(CentroRiabilitazione)
class CentroAdmin(admin.ModelAdmin):
    list_display = ("nome", "comune", "telefono", "attivo")
    list_filter = ("attivo",)
    search_fields = ("nome", "comune")


class TrattamentoInline(admin.TabularInline):
    model = Trattamento
    extra = 0


@admin.register(Ricovero)
class RicoveroAdmin(admin.ModelAdmin):
    list_display = ("codice", "specie", "causa", "centro", "data_ingresso", "esito")
    list_filter = ("esito", "causa", "centro", "specie__classe")
    search_fields = ("codice", "specie__nome_comune", "comune_ritrovamento")
    date_hierarchy = "data_ingresso"
    readonly_fields = ("codice", "creato_da", "creato_il", "modificato_da", "modificato_il")
    list_select_related = ("specie", "centro")
    inlines = [TrattamentoInline]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.creato_da = request.user
        obj.modificato_da = request.user
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        for trattamento in formset.save(commit=False):
            if not trattamento.registrato_da_id:
                trattamento.registrato_da = request.user
            trattamento.save()
        for eliminato in formset.deleted_objects:
            eliminato.delete()
        formset.save_m2m()
