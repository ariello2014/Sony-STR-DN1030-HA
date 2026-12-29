# Dokumentacja techniczna Sony STR-DN1030

Opis implementacji integracji 1.6.1 i obserwacji z prób na europejskim STR-DN1030. Wynik HTTP 200 oznacza przyjęcie żądania przez usługę. Potwierdzenie fizycznego efektu wymaga odczytu stanu lub obserwacji amplitunera.

## Komunikacja

| Mechanizm | Zastosowanie |
| --- | --- |
| UPnP / SOAP RenderingControl | GetVolume, SetVolume, GetMute, SetMute |
| UPnP / SOAP AVTransport | GetTransportInfo, GetMediaInfo do odczytu wskazówek zasilania |
| Sony IRCC-IP | X_SendIRCC do wysyłania kodów pilota |
| Sony CERS | Odkrywanie usług, rejestracja kontrolera, lista komend, źródła i status |

Domyślny port UPnP to 8080. Integracja odczytuje `/description.xml` i szuka adresu listy akcji CERS. Gdy adres nie jest dostępny, próbuje `http://ADRES:50001/cers/ActionList.xml`. Wykorzystuje adresy CERS zgłoszone przez ten sam amplituner. Porty i ścieżki są zależne od urządzenia.

Ścieżki SOAP używane przez kod

- `/RenderingControl/ctrl` — `urn:schemas-upnp-org:service:RenderingControl:1`
- `/AVTransport/ctrl` — `urn:schemas-upnp-org:service:AVTransport:1`
- `/upnp/control/IRCC` — `urn:schemas-sony-com:service:IRCC:1`

Żądania SOAP mają nagłówek `soapaction` z nazwą usługi i akcji. Kod IRCC jest przekazywany w elemencie `IRCCCode`. Dla poleceń specyficznych dla modelu integracja pobiera wartości z `getRemoteCommandList`. Część podstawowych poleceń jest zdefiniowana w `const.py` jako wartości zapasowe.

## Rejestracja

W trybie Media Remote Device Registration akcja `register` otrzymuje parametry `name`, `registrationType=initial` i `deviceId`. Dla tego modelu stosowany jest identyfikator z prefiksem `MediaRemote:`. Integracja tworzy stabilny identyfikator na podstawie ID wpisu konfiguracji HA i zachowuje go przy kolejnych żądaniach.

Nagłówki obejmują `X-CERS-DEVICE-ID`, `X-CERS-DEVICE-INFO` i `User-Agent`. Po rejestracji integracja sprawdza listę komend. Gdy nie uzyska listy, zgłasza błąd weryfikacji. Sam kod HTTP 200 z rejestracji nie dowodzi uzyskania uprawnień.

Zmiana wpisu konfiguracji HA może zmienić identyfikator kontrolera. Wtedy może być potrzebna ponowna rejestracja. Nie publikuj identyfikatora w zgłoszeniach.

## Źródła i tuner

`getSystemInformation` zwraca obsługiwane źródła. `getRemoteCommandList` dostarcza nazwy i kody IRCC. `getStatus` zwraca między innymi `source` i `zone2Source` w sekcji `viewing`.

Mapowanie źródeł strefy głównej w kodzie obejmuje między innymi `STR:BdDvdMain`, `STR:GameMain`, `STR:SatCatvMain`, `STR:TvMain`, `STR:TunerMain` i `STR:AirPlay`. Pozycja pojawia się na liście tylko wtedy, gdy zgłoszone źródło ma dostępne bezpośrednie polecenie. Wybór źródła czeka na dwa kolejne zgodne odczyty statusu. Przy braku potwierdzenia kończy próbę błędem.

Wcześniejsze przełączanie wejść po kolei powodowało wielokrotne klikanie przekaźnika. Obecna implementacja używa bezpośredniej komendy wejścia i nie ponawia jej w pętli. FM i AM korzystają z jednego przycisku TUNER. Integracja może nacisnąć go drugi raz po potwierdzeniu przeciwnego pasma. Brak potwierdzenia zatrzymuje przełączanie.

## Głośność i wyciszenie

Suwak wysyła `SetVolume` dla kanału Master. Wartość 0 w HA włącza mute bez ustawiania fizycznej głośności na zero. Dodatnia wartość ustawia poziom i w razie potrzeby wyłącza mute.

Odczyt `GetMute` jest źródłem stanu wyciszenia. Gdy odczyt chwilowo znika, koordynator zachowuje ostatni znany stan. Po odczycie wyłączenia wcześniej aktywnego mute wykonuje dodatkowy odczyt po krótkiej przerwie. Przy ustawianiu mute kod może użyć zgłoszonych przez Sony komend `MuteOn` lub `MuteOff`, jeśli odczyt stanu nie potwierdził żądania. Gdy ustawienie zwróci sukces, a odczyt jest niedostępny, stan może być tymczasowo przyjęty do czasu kolejnego odczytu.

Zaobserwowaliśmy opóźnienia w aktualizacji. Ikona na wyświetlaczu amplitunera jest chwilowa. Stan HA korzysta z odpowiedzi UPnP i okresowego odpytywania.

## Zasilanie główne

`STR:PowerMain` lub zapasowe polecenie IRCC przełącza zasilanie. Przełącznik HA zapamiętuje ostatni zadany stan. Na tunerze kod rozpoznaje aktywne URI `file://FM` i `file://AM` wraz z transportem PLAYING. Po wcześniejszym zaobserwowaniu tunera stan NO_MEDIA_PRESENT z pustym URI może wskazywać czuwanie.

Dla innych źródeł brak pewnego odczytu zasilania. Po komendzie zasilania wskazówka jest ignorowana przez 8 sekund. Przełącznik pozostaje dostępny w czuwaniu, aby umożliwić próbę wybudzenia. Skuteczność zależy od ustawień sieciowych i amplitunera. HDMI-CEC może niezależnie włączyć urządzenie.

## Zone 2

Lista komend badanego amplitunera zawierała `STR:PowerZone2`, `STR:CdZone2`, `STR:TunerZone2`, `STR:SourceZone2` oraz komendy zapisanych stacji Zone 2. Integracja udostępnia przełącznik zasilania Zone 2, jeśli komenda jest dostępna podczas uruchamiania. Wybór źródła Zone 2 nie jest wystawiony jako encja.

W próbie wysłano dwa polecenia zasilania. Oba zwróciły HTTP 200. Status CERS przed próbą, po pierwszym poleceniu i po drugim wskazywał `zone2Source=SOURCE`. Pole określa źródło, a nie zasilanie. Nie udało się potwierdzić fizycznego przełączenia przez odczyt sieciowy.

Przełącznik ma stan szacowany. Przy pierwszym użyciu nieznany stan oznacza wysłanie jednego polecenia przełączającego. Integracja zapisuje żądany stan po przyjęciu polecenia i odtwarza go po restarcie. Ręczna zmiana na pilocie może rozbieżnić stan HA. Po błędzie wysłania stan jest oznaczany jako nieznany, ponieważ żądanie mogło dotrzeć do amplitunera.

W wersji 1.6.1 starszy zapamiętany stan jest jednorazowo odwracany podczas odtwarzania. Pozwala to skorygować zgłoszony przypadek, w którym wskazanie HA było przeciwne do kontrolki ZONE 2. Kolejne restarty zachowują stan bez odwracania. Polecenie IRCC nadal działa jako przełącznik. Stan pozostaje szacowany i może się rozbieżnić po użyciu pilota.

W instrukcji Sony opisano ograniczenia wejść i konfiguracji Zone 2. Przy wyborze SOURCE wyjście Zone 2 nie przekazuje między innymi AirPlay i źródeł sieciowych. Strefa może działać przy głównej strefie w trybie czuwania. Szczegóły zawiera [instrukcja Sony, sekcja Zone 2, PDF po hiszpańsku](https://pro.sony/s3/cms-static-content/operation-manual/4420297521.pdf#page=97).

## Funkcje dźwięku i transport

Przyciski Sound Field +/− wysyłają komendy zmiany pola dźwiękowego. Sound Optimizer służy do optymalizacji dźwięku z uwzględnieniem warunków odsłuchu i poziomu głośności. Auto Volume wyrównuje różnice poziomu między materiałami. Przyciski tych dwóch funkcji przełączają ustawienie. Integracja nie odczytuje ich aktualnego stanu i nie udostępnia pełnego korektora parametrycznego.

W próbie amplituner przyjął komendy Sound Field, Sound Optimizer i Auto Volume. Podczas odsłuchu użytkownik potwierdził słyszalne zmiany. Przyciski stacji radiowych działają na strefie głównej. Odtwarzaj, Pauza, Stop i zmiana utworu wysyłają zgłoszone przez Sony komendy. Reakcja zależy od aktywnego źródła. Samo przyjęcie komendy nie gwarantuje zmiany stanu odtwarzacza.

## AirPlay, Bluetooth i PARTY

Po rozpoczęciu odtwarzania AirPlay status CERS wskazywał AirPlay. Informacje AVTransport mogły nie zawierać metadanych utworu. Integracja nie obiecuje tytułu, wykonawcy ani czasu odtwarzania dla każdego źródła.

Amplituner zgłaszał komendę Bluetooth, lecz w próbie po jej wysłaniu źródło pozostało GAME. Przycisk Bluetooth został usunięty w wersji 1.5.1. Dostępność komendy na liście nie potwierdza obsługi wejścia w danym wariancie sprzętu.

Usługa Sony Party udostępniała `X_GetState`. W próbie zwróciła IDLE i 0 słuchaczy. PARTY STREAMING pozwala udostępniać dźwięk zgodnym urządzeniom Sony w sieci. Funkcja wymaga kompatybilnych urządzeń. Integracja nie wystawia obecnie encji PARTY ani sterowania tą funkcją. [Opis Sony](https://www.sony.com/electronics/support/audio-components-receivers-amplifiers/str-vx4/articles/00012835).

## Odświeżanie i błędy

Koordynator planuje odświeżanie co 30 sekund. Wspólna kolejka rozdziela żądania do amplitunera co najmniej sekundową przerwą. Dłuższa odpowiedź, weryfikacja źródła lub inne żądania mogą wydłużyć operację. Niektóre odczyty i ustawienia głośności są ponawiane po błędzie połączenia. Komendy przełączające nie są automatycznie ponawiane po niejednoznacznym wyniku.

Blokada sterowania zapobiega nakładaniu się poleceń z encji. Błąd weryfikacji źródła lub mute jest zgłaszany w HA. Stan szacowany zasilania może odbiegać od fizycznego stanu po użyciu pilota, utracie połączenia lub restarcie amplitunera.

## Pliki

| Plik | Rola |
| --- | --- |
| `__init__.py` | Klient SOAP/IRCC, odczyt stanu, konfiguracja platform i akcje HA |
| `cers.py` | Rejestracja, wykrywanie, status i wybór źródeł |
| `coordinator.py` | Wspólne odświeżanie i serializacja sterowania |
| `number.py`, `select.py`, `switch.py` | Encje suwaka, źródła i przełączników |
| `button.py` | Przyciski komend Sony |
| `power.py`, `mute.py` | Logika wskazówek zasilania i potwierdzania wyciszenia |
| `config_flow.py`, `const.py`, `manifest.json` | Konfiguracja, stałe i metadane integracji |
| `brand/` | Ikony i logo integracji |

## Diagnostyka

1. Sprawdź dostępność amplitunera z sieci HA i port UPnP.
2. Wykonaj rejestrację Media Remote. Sprawdź komunikat błędu akcji.
3. W HA włącz logowanie debug dla integracji w ustawieniach urządzenia i odtwórz problem. Wyłącz debugowanie po zebraniu logu.
4. Porównaj stan fizyczny z encjami. Zapisz aktywne źródło, stan mute i wynik konkretnej akcji.
5. Przed udostępnieniem logów usuń adresy IP, identyfikatory kontrolera i dane prywatne.

Testy w `tests/` obejmują emulowane odpowiedzi CERS, wybór źródeł, ochronę przed powtarzaniem komend, sterowanie i odtwarzanie stanu encji. Testy sprzętowe należy wykonywać osobno. Wyniki z jednego egzemplarza nie gwarantują zgodności ze wszystkimi wariantami regionalnymi.
