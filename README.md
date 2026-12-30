# Sony STR-DN1030 dla Home Assistant


Integracja w pełni wygenerowana przy pomocy AI (GPT, Claude, Gemini).

Lokalna integracja Home Assistant do sterowania amplitunerem Sony STR-DN1030. Udostępnia osobne encje głośności, źródła, zasilania i wyciszenia oraz przyciski funkcji dźwięku i odtwarzania. Komunikacja odbywa się w sieci domowej przez UPnP/SOAP, IRCC-IP i Sony CERS.

**Wersja opisana w tej dokumentacji — 1.6.1.** Integracja jest nieoficjalna. Rozwijana na egzemplarzu STR-DN1030 w wersji europejskiej. Dostępność funkcji zależy od regionu, konfiguracji i oprogramowania amplitunera.

## Możliwości

| Encja | Działanie |
| --- | --- |
| Głośność | Suwak 0–100%. Wartość 0 włącza wyciszenie. Dodatnia wartość ustawia głośność i wyłącza wyciszenie. |
| Źródło | Wybór wejścia strefy głównej. Lista wynika z możliwości zgłoszonych przez amplituner. FM i AM są osobnymi pozycjami. |
| Zasilanie | Włączanie i wyłączanie strefy głównej za pomocą polecenia przełączającego. Stan jest szacowany. |
| Wyciszenie | Osobny przełącznik mute. Stan jest odczytywany z amplitunera. |
| Zasilanie Zone 2 | Przełącznik drugiej strefy, jeśli amplituner zgłasza polecenie zasilania. Stan jest szacowany. |

Przyciski obejmują Sound Field +/−, Sound Optimizer, Auto Volume, poprzednią i następną zapisaną stację oraz Odtwarzaj, Pauza, Stop, Następny i Poprzedni utwór. Przycisk jest dostępny, gdy amplituner zgłasza odpowiednią komendę. Rzeczywiste działanie zależy od źródła. Sound Optimizer i Auto Volume są przyciskami przełączającymi, bez odczytu ich stanu.

Integracja zawiera ikonę i logo przedstawiające stylizowany front amplitunera.

## Instalacja przez HACS

1. W HACS otwórz menu **Custom repositories** i dodaj [repozytorium](https://github.com/ariello2014/Sony-STR-DN1030-HA) jako **Integration**.
2. Pobierz integrację Sony STR-DN1030 i uruchom ponownie Home Assistant.
3. Wejdź w **Ustawienia → Urządzenia i usługi → Dodaj integrację** i wybierz **Sony STR-DN1030**.
4. Podaj adres IP amplitunera i port UPnP. Domyślny port to `8080`. Najlepiej nadać amplitunerowi stały adres w DHCP.
5. Zarejestruj HA w amplitunerze zgodnie z poniższą instrukcją.

Repozytorium zawiera komponent w `custom_components/sony_str_dn1030`. Przy instalacji ręcznej skopiuj ten katalog do `config/custom_components/` w HA i uruchom ponownie HA. Nie kopiuj całego repozytorium do katalogu komponentów.

## Rejestracja Media Remote

1. Włącz amplituner i uruchom w jego ustawieniach sieciowych **Media Remote Device Registration**.
2. Gdy tryb rejestracji jest aktywny, w HA otwórz **Narzędzia deweloperskie → Akcje**.
3. Wybierz `sony_str_dn1030.register_receiver` i wykonaj akcję. Przy jednym amplitunerze pozostaw dane puste.
4. Jeśli rejestracja się nie powiedzie, ponownie uruchom tryb rejestracji w amplitunerze i powtórz akcję. Po udanej rejestracji, jeśli Zone 2 się nie pojawiła, przeładuj integrację lub uruchom ponownie HA.

Integracja tworzy stały identyfikator kontrolera w formacie `MediaRemote:XX-XX-XX-XX-XX-XX`. Używa go w rejestracji i nagłówkach CERS. Sukces HTTP nie wystarcza do potwierdzenia rejestracji. Integracja sprawdza także, czy Sony udostępnia listę poleceń.

## Jak sterować

Na stronie urządzenia w HA dodaj do pulpitu suwak głośności, wybór źródła i potrzebne przełączniki. Identyfikatory encji zależą od nazwy urządzenia i istniejącego rejestru HA.

- **Źródło** wysyła bezpośrednią komendę wejścia zgłoszoną przez Sony. Integracja sprawdza wynik w stanie CERS. Nie powtarza automatycznie komendy wejścia w pętli.
- **FM / AM** korzystają z przycisku TUNER. Jeśli potrzeba zmiany pasma, integracja sprawdza zgłoszone pasmo przed kolejnym naciśnięciem. Bez potwierdzenia przerywa próbę.
- **Wyciszenie** korzysta z odczytu i ustawienia mute. Suwak pokazuje 0 podczas wyciszenia. Ustawienie dodatniej wartości przywraca dźwięk na wybranym poziomie.
- **Zasilanie** zapamiętuje ostatnie polecenie. Dla aktywnego tunera integracja wykorzystuje dodatkowe wskazówki z transportu UPnP. Dla pozostałych wejść stan może pozostać szacowany.
- **Zone 2** używa polecenia przełączającego `STR:PowerZone2`. CERS zwraca źródło strefy, lecz w naszych próbach nie zwrócił jej zasilania. HA zapamiętuje ostatnie ustawienie. Przy pierwszym użyciu nieznany stan oznacza, że polecenie przełączy aktualny stan fizyczny. Sprawdź amplituner i upewnij się, że wskazanie HA odpowiada rzeczywistości. Pilot może później rozbieżnić te stany.

W wersji 1.6.1 przywrócony stan Zone 2 ze starszej wersji jest jednorazowo odwracany, aby skorygować zgłoszoną rozbieżność wskazania. Aktualizacja nie wysyła przy tym polecenia do amplitunera. Jeżeli wcześniejsze wskazanie było już zgodne z urządzeniem, po aktualizacji może być odwrócone.

Zone 2 wymaga odpowiedniej konfiguracji i podłączenia. Możliwość odtwarzania zależy od wejścia i ustawień strefy. Przy `SOURCE` wyjście Zone 2 ma ograniczenia dla źródeł cyfrowych, w tym AirPlay. Szczegóły podaje [instrukcja Sony, sekcja Zone 2, PDF po hiszpańsku](https://pro.sony/s3/cms-static-content/operation-manual/4420297521.pdf#page=97).

## Akcje Home Assistant

Akcje można wywołać w Narzędziach deweloperskich lub automatyzacjach.

```yaml
action: sony_str_dn1030.set_mute
data:
  mute: true
```

```yaml
action: sony_str_dn1030.volume_step
data:
  direction: up
```

```yaml
action: sony_str_dn1030.register_receiver
data: {}
```

```yaml
action: sony_str_dn1030.send_command
data:
  command: volume_down
```

`set_mute`, `volume_step` i `register_receiver` przy wielu urządzeniach wymagają pola `entry_id` z identyfikatorem wpisu konfiguracji. `send_command` wysyła nazwane polecenie do wszystkich skonfigurowanych amplitunerów. Obsługuje między innymi `power_toggle`, `mute`, `volume_up`, `volume_down`, `home` i `num0`–`num9`. Uważaj na polecenia przełączające, zwłaszcza w automatyzacjach.

## Zasada działania

```mermaid
flowchart LR
  HA[Home Assistant] --> C[Koordynator integracji]
  C --> U[UPnP SOAP: RenderingControl i AVTransport]
  C --> I[IRCC-IP: polecenia pilota]
  C --> S[CERS: rejestracja, źródła i status]
  U --> R[Sony STR-DN1030]
  I --> R
  S --> R
```

Koordynator współdzieli odczyty między encjami. Planowany odstęp odświeżania wynosi 30 sekund. Żądania są kolejkowane i rozdzielane co najmniej sekundową przerwą po zakończeniu poprzedniego żądania. Ma to ograniczać przeciążenie starszego serwera amplitunera. Odczyty i weryfikacja poleceń mogą wydłużyć czas odpowiedzi.

UPnP odczytuje i ustawia głośność oraz mute. AVTransport dostarcza informacje o transporcie i URI, używane między innymi jako wskazówka zasilania tunera. IRCC wysyła kody pilota przez SOAP. CERS dostarcza listę obsługiwanych wejść, nazwy i kody poleceń oraz stan źródła. Integracja pobiera kody wejść z odpowiedzi amplitunera.

Szczegóły protokołów, obserwacje z testów i ograniczenia opisuje [dokumentacja techniczna](docs/PROTOKOL.md).

## Rozwiązywanie problemów

- **Brak źródeł lub niedostępne przyciski** — sprawdź połączenie z amplitunerem, wykonaj rejestrację Media Remote i przeładuj integrację.
- **Rejestracja nie działa** — upewnij się, że amplituner jest włączony i tryb rejestracji jest aktywny podczas wywołania akcji.
- **Źródło nie zmienia się** — sprawdź, czy wejście jest dostępne w danej wersji amplitunera. Integracja wymaga potwierdzenia źródła w CERS.
- **Nieprawidłowe zasilanie** — sprawdź stan fizyczny. Pilot i HDMI-CEC mogą zmienić stan niezależnie od HA. W Zone 2 odczyt zasilania nie jest dostępny.
- **Brak dźwięku Zone 2** — sprawdź połączenia, ustawienia wzmacniacza i ograniczenia wybranego źródła.
- **Brak ikony** — sprawdź wersję HA i uruchom ponownie HA po aktualizacji. Lokalne obrazy marki są obsługiwane od HA 2026.3.

Do zgłoszenia błędu dołącz wersję HA i integracji, model oraz region amplitunera, opis kroków i odpowiedni fragment logu. Usuń adresy IP, identyfikatory kontrolera i inne dane prywatne przed publikacją. Nie udostępniaj portów amplitunera do Internetu.

## Testy

W katalogu repozytorium uruchom `python -m unittest discover -s tests -v`. Testy protokołu wymagają `aiohttp`, a testy encji HA wymagają zainstalowanego pakietu Home Assistant. Testy automatyczne wykorzystują symulowane odpowiedzi i nie zastępują prób na amplitunerze.

## Zakres i ograniczenia

Integracja zastępuje dawną encję `media_player` osobnymi encjami. Po migracji sprawdź automatyzacje i pulpity korzystające ze starego odtwarzacza. Dawna encja jest usuwana z rejestru integracji przy uruchomieniu.

Bluetooth nie jest udostępniony jako przycisk. W próbie amplituner przyjął polecenie, lecz nie potwierdził zmiany źródła. PARTY STREAMING nie jest obecnie sterowane przez integrację. Ta funkcja służy do udostępniania dźwięku zgodnym urządzeniom Sony w sieci domowej.

Projekt jest nieoficjalny i nie jest powiązany z Sony ani Home Assistant.
