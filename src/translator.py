"""Module for translating Chinese text to English using BabelDOC and Gemini."""

import requests
import time
from typing import List
from config import Config

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


class BabelDOCTranslator:
    """Translate Chinese documents to English using BabelDOC API."""
    
    def __init__(self):
        """Initialize BabelDOC translator."""
        self.api_key = Config.BABELDOC_API_KEY
        self.base_url = Config.BABELDOC_API_URL
        print("BabelDOC translator initialized")
    
    def translate_text(self, chinese_text: str) -> str:
        """
        Translate Chinese text to English using BabelDOC.
        
        Args:
            chinese_text: Text in Chinese to translate
            
        Returns:
            Translated text in English
        """
        if not chinese_text or not chinese_text.strip():
            return ""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "text": chinese_text,
                "source_lang": "zh",
                "target_lang": "en",
                "preserve_format": True,  # Maintain formatting
                "domain": "religious"  # Optimize for Bible study content
            }
            
            response = requests.post(
                f"{self.base_url}/translate",
                json=payload,
                headers=headers,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                translation = result.get("translated_text", "")
                return translation
            else:
                print(f"BabelDOC API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"BabelDOC error: {e}")
            return None
    
    def translate_document(self, pdf_path: str, output_path: str) -> bool:
        """
        Translate entire PDF document using BabelDOC's document API.
        
        Args:
            pdf_path: Path to input PDF
            output_path: Path to save translated PDF
            
        Returns:
            True if successful, False otherwise
        """
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }
            
            # Upload document
            with open(pdf_path, 'rb') as f:
                files = {'file': f}
                data = {
                    'source_lang': 'zh',
                    'target_lang': 'en',
                    'preserve_format': True,
                    'domain': 'religious'
                }
                
                response = requests.post(
                    f"{self.base_url}/translate/document",
                    files=files,
                    data=data,
                    headers=headers,
                    timeout=300
                )
            
            if response.status_code == 200:
                # Save translated document
                with open(output_path, 'wb') as f:
                    f.write(response.content)
                print(f"✅ Document translated: {output_path}")
                return True
            else:
                print(f"BabelDOC document API error: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"BabelDOC document translation error: {e}")
            return False
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        Translate multiple text chunks.
        
        Args:
            texts: List of Chinese text strings
            
        Returns:
            List of translated English strings
        """
        translations = []
        total = len(texts)
        
        for i, text in enumerate(texts, 1):
            print(f"Translating chunk {i}/{total} with BabelDOC...")
            translation = self.translate_text(text)
            
            if translation is None:
                print("  ⚠️  Translation failed, will retry with fallback")
                translations.append(None)
            else:
                translations.append(translation)
            
            # Rate limiting
            time.sleep(0.5)
        
        return translations


class GeminiTranslator:
    """Translate Chinese text to English using Google Gemini (fallback)."""
    
    def __init__(self):
        """Initialize Gemini translator."""
        if not GEMINI_AVAILABLE:
            raise ImportError("google-generativeai not installed")
        
        genai.configure(api_key=Config.GEMINI_API_KEY)
        self.model = genai.GenerativeModel('gemini-pro')
        print("Gemini translator initialized (fallback)")
    
    def translate_text(self, chinese_text: str) -> str:
        """
        Translate Chinese text to English.
        
        Args:
            chinese_text: Text in Chinese to translate
            
        Returns:
            Translated text in English
        """
        if not chinese_text or not chinese_text.strip():
            return ""
        
        prompt = f"""Translate the following Chinese text to English. 
This is Bible study material, so please:
1. Use accurate biblical terminology
2. Maintain the tone and style appropriate for Bible study
3. Keep the structure and formatting as close to the original as possible
4. Only provide the translation, no explanations

Chinese text:
{chinese_text}

English translation:"""
        
        try:
            response = self.model.generate_content(prompt)
            translation = response.text.strip()
            return translation
        except Exception as e:
            print(f"Gemini translation error: {e}")
            return f"[Translation Error: {str(e)}]"
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        Translate multiple text chunks.
        
        Args:
            texts: List of Chinese text strings
            
        Returns:
            List of translated English strings
        """
        translations = []
        total = len(texts)
        
        for i, text in enumerate(texts, 1):
            print(f"Translating chunk {i}/{total} with Gemini...")
            translation = self.translate_text(text)
            translations.append(translation)
            time.sleep(1)  # Rate limiting
        
        return translations


class HybridTranslator:
    """Translator that uses BabelDOC first, falls back to Gemini."""
    
    def __init__(self):
        """Initialize hybrid translator."""
        self.babeldoc = BabelDOCTranslator()
        self.gemini = None
        
        # Only initialize Gemini if available and API key is set
        if GEMINI_AVAILABLE and Config.GEMINI_API_KEY:
            try:
                self.gemini = GeminiTranslator()
            except Exception as e:
                print(f"Gemini not available: {e}")
        
        print("Hybrid translator ready (BabelDOC → Gemini fallback)")
    
    def translate_text(self, chinese_text: str) -> str:
        """
        Translate text, trying BabelDOC first, then Gemini.
        
        Args:
            chinese_text: Text in Chinese to translate
            
        Returns:
            Translated text in English
        """
        # Try BabelDOC first
        translation = self.babeldoc.translate_text(chinese_text)
        
        # If failed, try Gemini as fallback
        if translation is None and self.gemini:
            print("  → Using Gemini fallback")
            translation = self.gemini.translate_text(chinese_text)
        
        return translation or ""
    
    def translate_document(self, pdf_path: str, output_path: str) -> bool:
        """
        Translate entire PDF document using BabelDOC's document API.
        This preserves format better than extracting and rebuilding.
        
        Args:
            pdf_path: Path to input PDF
            output_path: Path to save translated PDF
            
        Returns:
            True if successful, False otherwise
        """
        return self.babeldoc.translate_document(pdf_path, output_path)
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        Translate multiple text chunks with fallback support.
        
        Args:
            texts: List of Chinese text strings
            
        Returns:
            List of translated English strings
        """
        # Try BabelDOC for all texts
        translations = self.babeldoc.translate_batch(texts)
        
        # Use Gemini for any failed translations
        if self.gemini and None in translations:
            print("\nRetrying failed translations with Gemini...")
            for i, translation in enumerate(translations):
                if translation is None:
                    print(f"Retrying chunk {i+1}/{len(texts)}...")
                    translations[i] = self.gemini.translate_text(texts[i])
        
        return translations


if __name__ == "__main__":
    # Test translation
    translator = HybridTranslator()
    sample = "这是一个测试。上帝爱世人。"
    result = translator.translate_text(sample)
    print(f"Original: {sample}")
    print(f"Translated: {result}")
