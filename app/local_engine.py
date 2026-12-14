"""Reuse installed Argos weights for short subtitle inference."""
import os
import re
from pathlib import Path

from vision import key


class CaptionModel:
    def __init__(self, source, target, standard):
        self.standard = standard
        self.fast = None
        self.source, self.target = source, target
        try:
            import ctranslate2
            from argostranslate import package
            self.pkg = next(p for p in package.get_installed_packages()
                            if p.from_code == source and p.to_code == target
                            and (Path(p.package_path)/'model'/'model.bin').exists())
            types = ctranslate2.get_supported_compute_types('cpu')
            self.fast = ctranslate2.Translator(
                str(Path(self.pkg.package_path)/'model'), device='cpu',
                compute_type='int8' if 'int8' in types else 'default',
                inter_threads=1, intra_threads=min(4, max(1, (os.cpu_count() or 4)//2)))
        except Exception:
            # Composite routes and unsupported local models use Argos.
            self.fast = None

    def _infer(self, text, beam):
        tokens = self.pkg.tokenizer.encode(text)
        prefix = getattr(self.pkg, 'target_prefix', '')
        out = self.fast.translate_batch(
            [tokens], target_prefix=[[prefix]] if prefix else None,
            beam_size=beam, return_scores=False,
            max_decoding_length=max(32, 3*len(tokens)+12))[0].hypotheses[0]
        if prefix and out and out[0] == prefix:
            out = out[1:]
        return self.pkg.tokenizer.decode(out).strip()

    def _acceptable(self, original, result):
        if not key(result) or key(result) == key(original):
            return False
        if (self.source, self.target) != ('en', 'tr'):
            return True
        def words(line):
            return re.findall(r"[^\W\d_]+", line.replace("’", "'"))
        src, out = words(original), words(result)
        if not out:
            return False
        # Names, acronyms and common loan words can legitimately survive.
        common = set(("the she he it you we they does did that this these those of to is was "
                      "are were been through with from and but for my your our their have has "
                      "had would will not could should must just now then when how what why "
                      "where which who here there about into under over because without "
                      "watch learn subtitles knowledge someone something everyone "
                      "going want think know see never don doesn didn won really only").split())
        allowed = set("video internet online normal film test oyun anime telefon metro park "
                      "super motor robot program kamera radio model plan sistem spor otel "
                      "pilot pizza problem kontrol bir her can ben o on in an son en ve "
                      "me a i or as is de at no var yok bu sen ya".split())
        original_words = {w.casefold() for w in src}
        suspect = []
        for word in out:
            w = word.casefold()
            if w not in original_words or w in allowed:
                continue
            if w in common:
                return False
            if (word.istitle() and word in src) or (word.isupper() and word in src) or len(w)<3:
                continue
            suspect.append(w)
        if len(suspect)>=2 or any(len(w)>=5 for w in suspect):
            return False
        return True

    def translate(self, text, mode="balanced", cancel=None):
        def check_current():
            if cancel is not None and cancel.is_set():
                raise InterruptedError("superseded")
        check_current()
        line = ' '.join(text.split())
        if self.source == 'en':
            line = line.replace('’', "'").replace('‘', "'")
            line = re.sub(r"\s*'\s*(s|re|ve|ll|d|m|t)\b", r"'\1", line, flags=re.I)
            if line.isupper() and len(line.split()) > 1:
                line = line.capitalize()
            line = re.sub(r"\bi\b", "I", line)
        alternate = line
        if self.source == 'en':
            alternate = re.sub(r"\b(he|she|it)'s\s+(been|gone|done|had)\b",
                               r"\1 has \2", line, flags=re.I)
            if alternate[-1:] not in '.!?':
                alternate += '.'
        if self.fast is not None:
            try:
                beam_size = {"turbo":1,"quality":4,"auto":1}.get(mode,2)
                attempts = [(line, beam_size)]
                if mode not in ("auto", "turbo") or alternate != line:
                    attempts.append((alternate, 2 if mode in ("auto","turbo") else 4))
                for sentence, beam in dict.fromkeys(attempts):
                    check_current()
                    result = self._infer(sentence, beam)
                    if self._acceptable(text, result) and key(result) != key(sentence):
                        return result, 'CTranslate2'
            except InterruptedError:
                raise
            except Exception:
                self.fast = None
        # Retry independent sentences only if the direct pass failed.
        parts = re.split(r'(?<=[.!?])\s+(?=[A-Z])', alternate)
        if (self.source,self.target)==('en','tr') and 2 <= len(parts) <= 3:
            if self.fast is not None and mode in ("auto","turbo"):
                check_current()
                try:
                    prefix = getattr(self.pkg, "target_prefix", "")
                    batch = self.fast.translate_batch(
                        [self.pkg.tokenizer.encode(p) for p in parts],
                        target_prefix=[[prefix] for _ in parts] if prefix else None,
                        beam_size=1, return_scores=False, max_decoding_length=128)
                    pieces = []
                    for output in batch:
                        tokens = output.hypotheses[0]
                        if prefix and tokens[:1] == [prefix]:
                            tokens = tokens[1:]
                        pieces.append(self.pkg.tokenizer.decode(tokens).strip())
                    if len(parts)==len(pieces) and all(self._acceptable(a,b) for a,b in zip(parts,pieces)):
                        return " ".join(pieces), "CTranslate2 · batch"
                except (RuntimeError, ValueError, TypeError, AttributeError, IndexError):
                    pass
            pieces = []
            for part in parts:
                check_current()
                pieces.append(self.standard.translate(part).strip())
            if all(self._acceptable(a,b) for a,b in zip(parts,pieces)):
                return ' '.join(pieces), 'Argos · split'
        check_current()
        result = self.standard.translate(alternate).strip()
        if not self._acceptable(text, result) or key(result) == key(alternate):
            raise ValueError('unchanged_translation')
        return result, 'Argos'
