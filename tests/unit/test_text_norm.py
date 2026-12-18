"""M1-AC-05: golden tests for decoupled Spanish text normalisation."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from voxforge.text_norm import (
    MAX_TOKEN_PER_CHUNK,
    NORMALIZER_VERSION,
    PronunciationDictionary,
    normalize_spanish,
)

S_TECH = (
    "El servidor HTTP devuelve código 422 con RTF de 0,35 en CPU "
    "Ryzen 7 7730U usando Docker y JSON."
)
S_CAST = (
    "Perdona, ¿me puedes decir dónde está la parada del autobús que va a la "
    "plaza del centro a las siete y cuarto?"
)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # S_CAST / punctuation preservation
        (S_CAST, S_CAST),
        ("¡Hola, mundo! ¿Qué tal?", "¡Hola, mundo! ¿Qué tal?"),
        # Cardinals, apocope, gender and hundreds
        ("0", "cero"),
        ("1", "uno"),
        ("7", "siete"),
        ("16", "dieciséis"),
        ("21", "veintiuno"),
        ("22", "veintidós"),
        ("31", "treinta y uno"),
        ("100", "cien"),
        ("101", "ciento uno"),
        ("121", "ciento veintiuno"),
        ("200", "doscientos"),
        ("500", "quinientos"),
        ("1000", "mil"),
        ("2026", "dos mil veintiséis"),
        ("24000", "veinticuatro mil"),
        ("1000000", "un millón"),
        ("2000000", "dos millones"),
        (
            "123456789012",
            "uno dos tres cuatro cinco seis siete ocho nueve cero uno dos",
        ),
        (
            "1000000000",
            "uno cero cero cero cero cero cero cero cero cero",
        ),
        (
            "0,1234567890123",
            "cero coma uno dos tres cuatro cinco seis siete ocho nueve cero uno dos tres",
        ),
        ("ID1234567890", "ID1234567890"),
        ("/datos/Voxforge", "barra datos barra vóxforch"),
        (
            "Guarda los datos en /datos/Voxforge.",
            "Guarda los datos en barra datos barra vóxforch.",
        ),
        # URLs are preserved verbatim next to paths, dates and acronyms
        ("Ve a https://example.com/ruta/x", "Ve a https://example.com/ruta/x"),
        (
            "Consulta http://localhost:8000/health",
            "Consulta http://localhost:8000/health",
        ),
        (
            "El 18/12/2026 HTTP en /datos/Voxforge visita https://example.com/ruta/x",
            "El dieciocho de diciembre de dos mil veintiséis hache te te pe en "
            "barra datos barra vóxforch visita https://example.com/ruta/x",
        ),
        (
            "Abre http://127.0.0.1:8000/health?q=HTTP y 18/12/2026",
            "Abre http://127.0.0.1:8000/health?q=HTTP y "
            "dieciocho de diciembre de dos mil veintiséis",
        ),
        ("21 euros", "veintiún euros"),
        ("21 páginas", "veintiuna páginas"),
        ("1 euro", "un euro"),
        ("1 página", "una página"),
        ("200 páginas", "doscientas páginas"),
        ("100 euros", "cien euros"),
        ("21000 euros", "veintiún mil euros"),
        # Ordinals
        ("1.º", "primero"),
        ("1.ª", "primera"),
        ("2.º", "segundo"),
        ("3.er", "tercer"),
        ("4.ª", "cuarta"),
        # Decimals, negatives, ranges and percentages
        ("0,35", "cero coma treinta y cinco"),
        ("3,14", "tres coma catorce"),
        ("0,05", "cero coma cero cinco"),
        ("-23,3 dB", "menos veintitrés coma tres decibelios"),
        ("0,60–0,85", "cero coma sesenta a cero coma ochenta y cinco"),
        ("95 %", "noventa y cinco por ciento"),
        ("100 %", "cien por ciento"),
        ("1.234,56", "mil doscientos treinta y cuatro coma cincuenta y seis"),
        # Dates and times
        ("18/12/2026", "dieciocho de diciembre de dos mil veintiséis"),
        ("2026-12-18", "dieciocho de diciembre de dos mil veintiséis"),
        ("7:15", "las siete y cuarto"),
        ("14:30", "las dos y media"),
        ("14:30 h", "las dos y media"),
        ("0:00", "las doce en punto"),
        ("9:05", "las nueve y cinco"),
        # Currency and units
        ("12,50 €", "doce euros con cincuenta céntimos"),
        ("1,50 €", "un euro con cincuenta céntimos"),
        ("€12,50", "doce euros con cincuenta céntimos"),
        ("$20", "veinte dólares"),
        ("$20,50", "veinte dólares con cincuenta centavos"),
        ("512 MB", "quinientos doce megabytes"),
        ("4 GiB", "cuatro gibibytes"),
        ("50 ms", "cincuenta milisegundos"),
        ("2 s", "dos segundos"),
        ("24000 Hz", "veinticuatro mil hercios"),
        ("24 kHz", "veinticuatro kilohercios"),
        ("3 km/h", "tres kilómetros por hora"),
        ("25 °C", "veinticinco grados Celsius"),
        ("2×", "dos por"),
        # IPs, host:port, versions and mixed codes
        (
            "127.0.0.1:8000",
            "ciento veintisiete punto cero punto cero punto uno dos puntos ocho mil",
        ),
        (
            "127.0.0.1",
            "ciento veintisiete punto cero punto cero punto uno",
        ),
        ("localhost:8000", "localhost dos puntos ocho mil"),
        ("v4.0.1", "versión cuatro punto cero punto uno"),
        ("la versión v4.0.1", "la versión cuatro punto cero punto uno"),
        ("3.12.16", "tres punto doce punto dieciséis"),
        ("3.12", "tres punto doce"),
        ("7730U", "siete mil setecientos treinta u"),
        ("Q8_0", "cu ocho cero"),
        ("Q4_K_M", "cu cuatro ka eme"),
        ("24L", "veinticuatro ele"),
        ("6L", "seis ele"),
        ("Ryzen 7 7730U", "raizen siete siete mil setecientos treinta u"),
        # Roman numerals and abbreviations
        ("siglo XXI", "siglo veintiuno"),
        ("capítulo IV", "capítulo cuatro"),
        ("Carlos III", "Carlos tercero"),
        ("Isabel II", "Isabel segunda"),
        ("p. ej.", "por ejemplo"),
        ("EE. UU.", "Estados Unidos"),
        ("Sr.", "señor"),
        ("Sra.", "señora"),
        ("etc.", "etcétera."),
        # Full M0 technical phrase
        (
            S_TECH,
            "El servidor hache te te pe devuelve código cuatrocientos veintidós "
            "con erre te efe de cero coma treinta y cinco en ce pe ú raizen siete "
            "siete mil setecientos treinta u usando dóker y jota ese o ene.",
        ),
    ],
)
def test_golden_normalization(source: str, expected: str) -> None:
    result = normalize_spanish(source)
    assert result.normalized_text == expected
    assert result.version == NORMALIZER_VERSION


@pytest.mark.parametrize(
    ("term", "spoken"),
    [
        ("HTTP", "hache te te pe"),
        ("HTTPS", "hache te te pe ese"),
        ("API", "a pe i"),
        ("REST", "rest"),
        ("CPU", "ce pe ú"),
        ("GPU", "ge pe ú"),
        ("RAM", "ram"),
        ("VRAM", "uve erre a eme"),
        ("RTF", "erre te efe"),
        ("RTFx", "erre te efe equis"),
        ("TTFA", "te te efe a"),
        ("TTS", "te te ese"),
        ("STT", "ese te te"),
        ("ASR", "a ese erre"),
        ("WER", "uve doble e erre"),
        ("CER", "ce e erre"),
        ("LLM", "ele ele eme"),
        ("JSON", "jota ese o ene"),
        ("YAML", "i griega a eme ele"),
        ("SQL", "ese cu ele"),
        ("SSH", "ese ese hache"),
        ("URL", "u erre ele"),
        ("CLI", "ce ele i"),
        ("WAV", "uave"),
        ("PCM", "pe ce eme"),
        ("GGUF", "ge ge u efe"),
        ("ONNX", "o ene ene equis"),
        ("AVX2", "a uve equis dos"),
        ("SHA-256", "ese hache a doscientos cincuenta y seis"),
        ("UUID", "u u i de"),
        ("Docker", "dóker"),
        ("Ryzen", "raizen"),
        ("Linux", "linucs"),
        ("Python", "paiton"),
        ("Rust", "rust"),
        ("GitHub", "guitjab"),
        ("PyTorch", "paitorch"),
        ("FastAPI", "fast a pe i"),
        ("Prometheus", "prometeus"),
        ("Grafana", "grafana"),
        ("streaming", "estriming"),
        ("benchmark", "bénchmark"),
        ("fine-tune", "fáin tun"),
    ],
)
def test_acronyms_it_terms_and_code_switching(term: str, spoken: str) -> None:
    result = normalize_spanish(f"Uso {term} aquí")
    assert result.normalized_text == f"Uso {spoken} aquí"
    assert "dictionary" in result.applied_rules


def test_url_preservation_is_traceable_and_does_not_trigger_paths() -> None:
    result = normalize_spanish("Ve a https://example.com/ruta/x")
    assert result.normalized_text == "Ve a https://example.com/ruta/x"
    assert "urls" in result.applied_rules
    assert "paths" not in result.applied_rules


def test_applied_rules_and_result_fields() -> None:
    result = normalize_spanish("El 18/12/2026 a las 7:15 pagué 12,50 €")
    assert result.normalized_text == (
        "El dieciocho de diciembre de dos mil veintiséis a las siete y cuarto "
        "pagué doce euros con cincuenta céntimos"
    )
    assert {"dates", "times", "currency"} <= set(result.applied_rules)
    assert result.version == NORMALIZER_VERSION
    assert isinstance(result.warnings, list)
    assert isinstance(result.chunks, list)
    assert " ".join(result.chunks) == result.normalized_text


def test_disabled_normalization_is_exact_noop() -> None:
    source = "  El servidor HTTP devuelve 422 y 0,35 con 12,50 €  \n"
    result = normalize_spanish(source, enabled=False)
    assert result.normalized_text == source
    assert result.applied_rules == []
    assert result.warnings == []
    assert " ".join(result.chunks) == " ".join(source.split())


def test_empty_input() -> None:
    result = normalize_spanish("   ")
    assert result.normalized_text == ""
    assert result.chunks == []
    assert result.applied_rules == []


def test_custom_dictionary_from_json_and_yaml(tmp_path: Path) -> None:
    json_path = tmp_path / "dict.json"
    json_path.write_text(
        '{"Granada": "graná", "HTTP": "hache te te pe personalizada"}',
        encoding="utf-8",
    )
    dictionary = PronunciationDictionary.from_file(json_path)
    result = normalize_spanish(
        "Granada, granada y HTTP",
        dictionary=dictionary,
    )
    assert result.normalized_text == "graná, graná y hache te te pe personalizada"
    assert "dictionary" in result.applied_rules

    yaml_path = tmp_path / "dict.yaml"
    yaml_path.write_text(
        yaml.safe_dump(
            {
                "entries": {
                    "Voxforge": "vóxforch",
                    "API": {"pronunciation": "a pe i", "case_sensitive": True},
                }
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    yaml_dict = PronunciationDictionary.from_file(yaml_path)
    rendered = normalize_spanish(
        "voxforge y API y Api",
        dictionary=yaml_dict,
    )
    assert rendered.normalized_text == "vóxforch y a pe i y Api"


def test_case_sensitive_dictionary_entry() -> None:
    dictionary = PronunciationDictionary(
        {"Foo": {"pronunciation": "fu", "case_sensitive": True}},
        include_defaults=False,
    )
    result = normalize_spanish("Foo foo", dictionary=dictionary)
    assert result.normalized_text == "fu foo"


def test_invalid_dictionary_file_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('[{"term": "x"}]', encoding="utf-8")
    with pytest.raises(ValueError):
        PronunciationDictionary.from_file(bad)
    bad_value = tmp_path / "bad_value.json"
    bad_value.write_text('{"HTTP": 42}', encoding="utf-8")
    with pytest.raises(ValueError):
        PronunciationDictionary.from_file(bad_value)


def test_chunking_respects_max_tokens_and_punctuation() -> None:
    assert MAX_TOKEN_PER_CHUNK == 50
    sentence = " ".join(["palabra"] * 70)
    text = f"¿Cuánto cuesta 21 euros? {sentence}. Fin."
    result = normalize_spanish(text)
    assert len(result.chunks) >= 3
    assert all(len(chunk.split()) <= MAX_TOKEN_PER_CHUNK for chunk in result.chunks)
    assert " ".join(result.chunks) == result.normalized_text
    assert "chunking" in result.applied_rules
    assert any("¿Cuánto cuesta veintiún euros?" in chunk for chunk in result.chunks)


def test_chunking_does_not_cut_number_expansion_mid_phrase() -> None:
    phrase = "El paquete pesa 0,35 gigabytes y cuesta 12,50 €, " + " ".join(["con"] * 48) + "."
    result = normalize_spanish(phrase)
    assert all(len(chunk.split()) <= MAX_TOKEN_PER_CHUNK for chunk in result.chunks)
    assert " ".join(result.chunks) == result.normalized_text
    assert "cero coma treinta y cinco gigabytes" in result.normalized_text
    assert "doce euros con cincuenta céntimos" in result.normalized_text
