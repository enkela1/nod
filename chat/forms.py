from django import forms

class SendMessageForm(forms.Form): 
    message = forms.CharField(max_length=400, widget=forms.TextInput(attrs={'placeholder': 'Write a message...'}))