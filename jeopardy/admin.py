from django.contrib import admin
from django.utils.html import format_html

from .models import Game, Media, MediaKind, Question, Submission, SubmissionMedia


class MediaInline(admin.TabularInline):
    model = Media
    extra = 2
    fields = ("kind", "file", "order", "preview")
    readonly_fields = ("preview",)

    @admin.display(description="Preview")
    def preview(self, obj):
        if not obj or not obj.file:
            return ""
        if obj.kind == MediaKind.VIDEO:
            return format_html('<video src="{}" style="max-height:80px" muted></video>', obj.file.url)
        return format_html('<img src="{}" style="max-height:80px;border-radius:4px">', obj.file.url)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("question", "category", "value", "is_final", "used", "next_game", "last_year", "media_count")
    list_editable = ("used", "next_game", "last_year")
    list_filter = ("category", "is_final", "used", "next_game", "last_year")
    search_fields = ("question", "answer", "category")
    inlines = [MediaInline]
    actions = ["mark_unused", "mark_used", "tick_next_game", "untick_next_game"]
    fieldsets = (
        (None, {"fields": ("category", "value", "is_final", "question", "answer", "link")}),
        ("Dealing", {"fields": ("next_game", "last_year", "used", "source")}),
    )

    @admin.display(description="Media")
    def media_count(self, obj):
        return obj.media.count()

    @admin.action(description="Mark selected as unused")
    def mark_unused(self, request, queryset):
        queryset.update(used=False, used_at=None)

    @admin.action(description="Mark selected as used")
    def mark_used(self, request, queryset):
        for q in queryset:
            q.mark_used()

    @admin.action(description="Tick 'Next game'")
    def tick_next_game(self, request, queryset):
        queryset.update(next_game=True)

    @admin.action(description="Untick 'Next game'")
    def untick_next_game(self, request, queryset):
        queryset.update(next_game=False)


class SubmissionMediaInline(admin.TabularInline):
    model = SubmissionMedia
    extra = 0


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("question", "category", "submitter", "created")
    inlines = [SubmissionMediaInline]
    actions = ["approve"]

    @admin.action(description="Add selected to the question bank")
    def approve(self, request, queryset):
        for s in queryset:
            s.approve()


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("__str__", "practice", "created")
