from django import forms
from django.utils import timezone


class FetchForm(forms.Form):
    job = forms.RegexField(
        r"^[A-Za-z0-9 .+#/&-]{3,60}$", label="Job title", strip=True,
        error_messages={"invalid": "Use 3 to 60 letters, digits, spaces or . + # / & -"},
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "data scientist"}))
    year = forms.IntegerField(widget=forms.NumberInput(attrs={"class": "form-control"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        this_year = timezone.now().year
        self.fields["year"].initial = this_year - 1
        self.fields["year"].min_value, self.fields["year"].max_value = 2012, this_year + 1

    def is_valid(self):
        valid = super().is_valid()
        if not valid:
            # Put the cursor on the first field to correct, so its message is read out.
            name = next((n for n in self.errors if n in self.fields), None)
            if name:
                self.fields[name].widget.attrs["autofocus"] = True
        return valid

    def clean_year(self):
        year = self.cleaned_data["year"]
        if not 2012 <= year <= timezone.now().year + 1:
            raise forms.ValidationError("Choose a year from 2012 onwards.")
        return year
