"""
Forms for the attendance management system.
"""
from django import forms
from .models import DEPARTMENT_CHOICES, SEMESTER_CHOICES


class StudentForm(forms.Form):
    """Form for adding a single student."""
    name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'Enter student name',
            'id': 'student-name-input',
        })
    )
    roll_number = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'Enter roll number',
            'id': 'student-roll-input',
        })
    )
    semester = forms.ChoiceField(
        choices=SEMESTER_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'student-semester-select',
        })
    )
    department = forms.ChoiceField(
        choices=DEPARTMENT_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'student-department-select',
        })
    )


class SubjectForm(forms.Form):
    """Form for adding a single subject."""
    department = forms.ChoiceField(
        choices=DEPARTMENT_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'subject-department-select',
        })
    )
    semester = forms.ChoiceField(
        choices=SEMESTER_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'subject-semester-select',
        })
    )
    name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'Enter subject name',
            'id': 'subject-name-input',
        })
    )
    code = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'Enter subject code',
            'id': 'subject-code-input',
        })
    )


class CSVUploadForm(forms.Form):
    """Form for uploading CSV files."""
    csv_file = forms.FileField(
        widget=forms.FileInput(attrs={
            'class': 'form-file-input',
            'accept': '.csv',
            'id': 'csv-file-input',
        })
    )


class FilterForm(forms.Form):
    """Form for filtering by department and semester."""
    department = forms.ChoiceField(
        choices=DEPARTMENT_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select filter-select',
            'id': 'filter-department-select',
        })
    )
    semester = forms.ChoiceField(
        choices=SEMESTER_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select filter-select',
            'id': 'filter-semester-select',
        })
    )
