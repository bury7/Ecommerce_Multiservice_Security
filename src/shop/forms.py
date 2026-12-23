from django import forms

from shop.models import Product, Review
from shop.services.cart import MAX_QUANTITY


class SearchForm(forms.Form):
    q = forms.CharField(max_length=100, required=False)
    category = forms.ChoiceField(choices=[("", "All"), *Product.Category.choices], required=False)


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=MAX_QUANTITY, initial=1)


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("text",)
        labels = {"text": "Your review"}
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}
