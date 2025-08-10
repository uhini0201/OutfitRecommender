from django.db import models

class OutfitRecommendation(models.Model):
    item = models.CharField(max_length=100)
    occasion = models.CharField(max_length=100)
    theme = models.CharField(max_length=100)
    vibe = models.CharField(max_length=100)
    colors = models.CharField(max_length=255)  # Comma-separated string for simplicity
    image_url = models.URLField(blank=True, null=True)

    def to_dict(self):
        return {
            "item": self.item,
            "occasion": self.occasion,
            "theme": self.theme,
            "vibe": self.vibe,
            "colors": [c.strip() for c in self.colors.split(',')],
            "image_url": self.image_url
        }

    def __str__(self):
        return self.item
