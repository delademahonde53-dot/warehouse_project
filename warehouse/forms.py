from django import forms
from django.forms import inlineformset_factory
from .models import Operation, OperationItem, Product, Supplier


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "sku", "category", "supplier", "unit", "price",
                  "min_stock", "description", "image"]

    def clean_sku(self):
        sku = self.cleaned_data["sku"].strip().upper()
        if len(sku) < 3:
            raise forms.ValidationError("Артикул слишком короткий.")
        return sku


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "contact_person", "phone", "email", "address"]


class OperationForm(forms.ModelForm):
    class Meta:
        model = Operation
        fields = ["type", "supplier", "comment"]


OperationItemFormSet = inlineformset_factory(
    Operation, OperationItem,
    fields=["product", "quantity", "price"],
    extra=3, can_delete=True,
)