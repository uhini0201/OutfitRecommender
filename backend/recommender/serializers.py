from rest_framework import serializers
from .models import OutfitInput

class OutfitInputSerializer(serializers.ModelSerializer):
    class Meta:
        model = OutfitInput
        fields = '__all__'
