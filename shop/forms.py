from django import forms

from shop.cart import MAX_QUANTITY
from shop.models import Review


class SearchForm(forms.Form):
    q = forms.CharField(max_length=100, required=False)


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=MAX_QUANTITY, initial=1)


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("text",)
        labels = {"text": "Your review"}
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}
