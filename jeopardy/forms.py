from django import forms
from django.conf import settings

from .models import Submission, is_video_name


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Accepts several files from one <input type=file multiple>."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        kwargs.setdefault("required", False)
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data if d]
        return [single(data, initial)] if data else []


def check_size(files):
    for f in files:
        limit = settings.MAX_VIDEO_MB if is_video_name(f.name) else settings.MAX_PHOTO_MB
        if f.size > limit * 1024 * 1024:
            raise forms.ValidationError(
                f'"{f.name}" is {f.size / 1048576:.0f} MB; the limit is {limit} MB. '
                "Please send a smaller copy (on a Mac: QuickTime, File > Export As > 720p)."
            )
    return files


class SubmissionForm(forms.ModelForm):
    q_photos = MultipleFileField(label="Photos for the question",
                                 widget=MultipleFileInput(attrs={"accept": "image/*,video/*"}))
    a_photos = MultipleFileField(label="Photos for the answer (optional)",
                                 widget=MultipleFileInput(attrs={"accept": "image/*"}))
    videos = MultipleFileField(label="Videos (optional)",
                               widget=MultipleFileInput(attrs={"accept": "video/*,.mov,.mp4,.m4v"}))

    class Meta:
        model = Submission
        fields = ["submitter", "category", "value", "is_final", "question", "answer"]
        widgets = {
            "question": forms.Textarea(attrs={"rows": 3}),
            "answer": forms.Textarea(attrs={"rows": 2}),
            "category": forms.TextInput(attrs={"list": "catlist", "autocomplete": "off"}),
        }

    def clean_q_photos(self):
        return check_size(self.cleaned_data["q_photos"])

    def clean_a_photos(self):
        return check_size(self.cleaned_data["a_photos"])

    def clean_videos(self):
        return check_size(self.cleaned_data["videos"])
