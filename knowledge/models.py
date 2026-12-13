from django.db import models


class KnowledgeChunk(models.Model):
    """One short training card used for retrieval (RAG) and shown as 'Learn more'."""

    cid = models.CharField(max_length=16, unique=True)
    title = models.CharField(max_length=160)
    text = models.TextField()
    scenario_types = models.JSONField(default=list)   # ["email"] or ["all"]
    categories = models.JSONField(default=list)       # red-flag categories this card explains
    source_label = models.CharField(max_length=200, blank=True)
    source_url = models.URLField(blank=True)
    reviewed = models.BooleanField(default=False, help_text="Checked by a human against the source")

    class Meta:
        ordering = ["cid"]

    def __str__(self):
        return f"{self.cid}: {self.title}"
