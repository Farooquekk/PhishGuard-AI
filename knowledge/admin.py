from django.contrib import admin

from .models import KnowledgeChunk


@admin.register(KnowledgeChunk)
class KnowledgeChunkAdmin(admin.ModelAdmin):
    list_display = ("cid", "title", "reviewed", "source_label")
    list_filter = ("reviewed",)
    search_fields = ("cid", "title", "text")
