# Audit profilů a návodů pro vstup do bootloaderu

> Strukturální inventura ke dni 2026-11-27. Stav lokálních pracovních souborů, nikoliv potvrzení jejich zveřejnění nebo správného flashování.

## Rozsah a omezení

- Lokální katalog: 181 profilů. Každý řádek níže představuje profil, nikoli nutně samostatnou desku.
- EZFlash: 105 variant z větve textual, commit `061fb69f0627730244c9a51481500a96b7fa3604`. Zdroj: https://github.com/Klipper-EZFlash/klipper-ezflash/blob/061fb69f0627730244c9a51481500a96b7fa3604/klipper_ezflash/boards/boards.json
- Přesná shoda názvu, revize, čipu a dokumentace výrobce dosud nebyla pro všech 105 variant jednotlivě manuálně ověřena. Nezaměňovat podobné revize.
- Označení `ready` je výsledek interní kontroly úplnosti sestavení; není to ověření hodnot, návodu nebo skutečného flashování.
- `specific` znamená pouze neprázdný nekonvenční seznam kroků, nikoliv validovaný nebo kompletní návod.
- Strukturální načtení v tomto auditu použilo vestavěný YAML fallback bez PyYAML. U 23 profilů fallback chybně načte třetí instrukci obsahující `0483:df11` jako mapu namísto textového řetězce. Při použití PyYAML je potřeba chování ověřit samostatně. Tato chyba může znepřehlednit zobrazení instrukcí.
- Zvlášť zkontrolovat oddělení vstupních kroků od kroků po flashování; GUI aktuálně zobrazuje celý `physical_steps` před flashováním.
- `supports_dfu` v API zahrnuje také RP2040 BOOTSEL, ale discovery a výběr v průvodci se nyní zaměřují na STM32 `0483:df11`.
- U USB-CAN bridge průvodce automaticky nabízí varianty Katapult CAN podle přítomnosti pinů. Komunikační cesta bootloaderu a následné obnovení bridge vyžadují samostatné ověření; nejde o potvrzení funkčního postupu.

## Souhrn

| Kategorie | Počet |
|---|---:|
| Lokální profily | 181 |
| Profily, které API označí jako supports_dfu | 45 |
| Z těchto 45 bez fyzických kroků | 14 |
| Z těchto 45 s obecným STM32 DFU textem | 23 |
| Z těchto 45 s ostatními vyplněnými kroky | 8 |
| Z těchto 45 s alespoň jedním cílem flashování | 43 |
| Z těchto 45 s interním verification.ready | 41 |
| EZFlash varianty / s bootrom_entry / s post_bootloader | 105 / 105 / 30 |

## Všechny lokální profily

Sloupce zachycují skutečné načtení katalogu. `missing` = žádné physical_steps; `generic` = jen standardní text obsahující „Put the board into STM32 DFU mode“; `specific` = ostatní vyplněné kroky.

| ID profilu | Název | Initial method | Kroky | supports_dfu | Cíle | ready | Soubor |
|---|---|---|---|---|---|---|---|
| cartographer_can | Cartographer CAN | cartographer_vendor_script | specific | ne | - | ne | profiles/cartographer/cartographer/can/cartographer_can.yaml |
| cartographer_usb | Cartographer USB | cartographer_vendor_script | missing | ne | - | ne | profiles/cartographer/cartographer/usb/cartographer_usb.yaml |
| btt_kraken | BigTreeTech KRAKEN V1.0/V1.1 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/kraken/btt_kraken.yaml |
| esoterical_bigtreetech_kraken_usb_can_bridge | BigTreeTech Kraken USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/kraken/esoterical_bigtreetech_kraken_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_kraken | BigTreeTech Kraken | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/kraken/esoterical_can_mainboard_bigtreetech_kraken.yaml |
| esoterical_usb_mainboard_bigtreetech_kraken | BigTreeTech Kraken USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/kraken/esoterical_usb_mainboard_bigtreetech_kraken.yaml |
| esoterical_bigtreetech_manta_e3ez_usb_can_bridge | BigTreeTech Manta E3EZ USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/manta_e3ez/esoterical_bigtreetech_manta_e3ez_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_manta_e3ez | BigTreeTech Manta E3EZ | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_e3ez/esoterical_can_mainboard_bigtreetech_manta_e3ez.yaml |
| esoterical_usb_mainboard_bigtreetech_manta_e3ez | BigTreeTech Manta E3EZ USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_e3ez/esoterical_usb_mainboard_bigtreetech_manta_e3ez.yaml |
| btt_manta_m4p | BigTreeTech Manta M4P | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m4p/btt_manta_m4p.yaml |
| btt_manta_m5p | BigTreeTech Manta M5P | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m5p/btt_manta_m5p.yaml |
| esoterical_bigtreetech_manta_m5p_v10_usb_can_bridge | BigTreeTech Manta M5P V1.0 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/manta_m5p_v10/esoterical_bigtreetech_manta_m5p_v10_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_manta_m5p_v10 | BigTreeTech Manta M5P V1.0 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m5p_v10/esoterical_can_mainboard_bigtreetech_manta_m5p_v10.yaml |
| esoterical_usb_mainboard_bigtreetech_manta_m5p_v10 | BigTreeTech Manta M5P V1.0 USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m5p_v10/esoterical_usb_mainboard_bigtreetech_manta_m5p_v10.yaml |
| btt_manta_m8p | BigTreeTech Manta M8P | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m8p/btt_manta_m8p.yaml |
| esoterical_bigtreetech_manta_m8p_v1_1_usb_can_bridge | BigTreeTech Manta M8P V1.1 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/manta_m8p_v1_1/esoterical_bigtreetech_manta_m8p_v1_1_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_manta_m8p_v1_1 | BigTreeTech Manta M8P V1.1 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m8p_v1_1/esoterical_can_mainboard_bigtreetech_manta_m8p_v1_1.yaml |
| esoterical_usb_mainboard_bigtreetech_manta_m8p_v1_1 | BigTreeTech Manta M8P V1.1 USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m8p_v1_1/esoterical_usb_mainboard_bigtreetech_manta_m8p_v1_1.yaml |
| btt_manta_m8p_v20 | BigTreeTech Manta M8P V2.0 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m8p_v20/btt_manta_m8p_v20.yaml |
| esoterical_bigtreetech_manta_m8p_v20_usb_can_bridge | BigTreeTech Manta M8P V2.0 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/manta_m8p_v20/esoterical_bigtreetech_manta_m8p_v20_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_manta_m8p_v20 | BigTreeTech Manta M8P V2.0 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m8p_v20/esoterical_can_mainboard_bigtreetech_manta_m8p_v20.yaml |
| esoterical_usb_mainboard_bigtreetech_manta_m8p_v20 | BigTreeTech Manta M8P V2.0 USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/manta_m8p_v20/esoterical_usb_mainboard_bigtreetech_manta_m8p_v20.yaml |
| btt_octopus | BigTreeTech Octopus | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus/btt_octopus.yaml |
| esoterical_can_mainboard_bigtreetech_octopus | BigTreeTech Octopus | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus/esoterical_can_mainboard_bigtreetech_octopus.yaml |
| esoterical_usb_mainboard_bigtreetech_octopus | BigTreeTech Octopus USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus/esoterical_usb_mainboard_bigtreetech_octopus.yaml |
| btt_octopus_max_ez | BigTreeTech Octopus MAX EZ | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus_max_ez/btt_octopus_max_ez.yaml |
| esoterical_bigtreetech_octopus_max_ez_usb_can_bridge | BigTreeTech Octopus Max EZ USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/octopus_max_ez/esoterical_bigtreetech_octopus_max_ez_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_octopus_max_ez | BigTreeTech Octopus Max EZ | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus_max_ez/esoterical_can_mainboard_bigtreetech_octopus_max_ez.yaml |
| esoterical_usb_mainboard_bigtreetech_octopus_max_ez | BigTreeTech Octopus Max EZ USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus_max_ez/esoterical_usb_mainboard_bigtreetech_octopus_max_ez.yaml |
| btt_octopus_pro | BigTreeTech Octopus Pro | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus_pro/btt_octopus_pro.yaml |
| esoterical_bigtreetech_octopus_pro_v1_1_usb_can_bridge | BigTreeTech Octopus Pro v1.1 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/octopus_pro_v1_1/esoterical_bigtreetech_octopus_pro_v1_1_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_octopus_pro_v1_1 | BigTreeTech Octopus Pro v1.1 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus_pro_v1_1/esoterical_can_mainboard_bigtreetech_octopus_pro_v1_1.yaml |
| esoterical_bigtreetech_octopus_stm32f407_usb_can_bridge | BigTreeTech Octopus STM32F407 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/octopus_stm32f407/esoterical_bigtreetech_octopus_stm32f407_usb_can_bridge.yaml |
| esoterical_bigtreetech_octopus_stm32f429_usb_can_bridge | BigTreeTech Octopus STM32F429 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/octopus_stm32f429/esoterical_bigtreetech_octopus_stm32f429_usb_can_bridge.yaml |
| esoterical_bigtreetech_octopus_stm32f446_usb_can_bridge | BigTreeTech Octopus STM32F446 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/octopus_stm32f446/esoterical_bigtreetech_octopus_stm32f446_usb_can_bridge.yaml |
| esoterical_bigtreetech_octopus_stm32h723_usb_can_bridge | BigTreeTech Octopus STM32H723 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/octopus_stm32h723/esoterical_bigtreetech_octopus_stm32h723_usb_can_bridge.yaml |
| esoterical_bigtreetech_octopus_x7_usb_can_bridge | BigTreeTech Octopus X7 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/octopus_x7/esoterical_bigtreetech_octopus_x7_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_octopus_x7_troodon | BigTreeTech Octopus X7 (Troodon) | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus_x7_troodon/esoterical_can_mainboard_bigtreetech_octopus_x7_troodon.yaml |
| esoterical_usb_mainboard_bigtreetech_octopus_x7_troodon | BigTreeTech Octopus X7 (Troodon) USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/octopus_x7_troodon/esoterical_usb_mainboard_bigtreetech_octopus_x7_troodon.yaml |
| btt_skr_3 | BigTreeTech SKR 3 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_3/btt_skr_3.yaml |
| esoterical_bigtreetech_skr_3_usb_can_bridge | BigTreeTech SKR-3 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/skr_3/esoterical_bigtreetech_skr_3_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_skr_3 | BigTreeTech SKR-3 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_3/esoterical_can_mainboard_bigtreetech_skr_3.yaml |
| esoterical_usb_mainboard_bigtreetech_skr_3 | BigTreeTech SKR-3 USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_3/esoterical_usb_mainboard_bigtreetech_skr_3.yaml |
| btt_skr_3_ez | BigTreeTech SKR 3 EZ | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_3_ez/btt_skr_3_ez.yaml |
| esoterical_can_mainboard_bigtreetech_skr_3_ez | BigTreeTech SKR-3 EZ | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_3_ez/esoterical_can_mainboard_bigtreetech_skr_3_ez.yaml |
| esoterical_usb_mainboard_bigtreetech_skr_3_ez | BigTreeTech SKR-3 EZ USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_3_ez/esoterical_usb_mainboard_bigtreetech_skr_3_ez.yaml |
| esoterical_bigtreetech_skr_3_ez_stm32h723_usb_can_bridge | BigTreeTech SKR-3 EZ STM32H723 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/skr_3_ez_stm32h723/esoterical_bigtreetech_skr_3_ez_stm32h723_usb_can_bridge.yaml |
| esoterical_bigtreetech_skr_3_ez_stm32h743_usb_can_bridge | BigTreeTech SKR-3 EZ STM32H743 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/skr_3_ez_stm32h743/esoterical_bigtreetech_skr_3_ez_stm32h743_usb_can_bridge.yaml |
| btt_skr_mini_e3 | BigTreeTech SKR MINI E3 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_mini_e3/btt_skr_mini_e3.yaml |
| btt_skr_pico | BigTreeTech SKR Pico | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_pico/btt_skr_pico.yaml |
| esoterical_bigtreetech_skr_pico_usb_can_bridge | BigTreeTech SKR Pico USB-CAN bridge | rp2040_bootsel_make_flash | specific | ano | katapult:usb | ano | profiles/mainboard/bigtreetech/skr_pico/esoterical_bigtreetech_skr_pico_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_skr_pico | BigTreeTech SKR Pico | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_pico/esoterical_can_mainboard_bigtreetech_skr_pico.yaml |
| esoterical_usb_mainboard_bigtreetech_skr_pico | BigTreeTech SKR Pico USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_pico/esoterical_usb_mainboard_bigtreetech_skr_pico.yaml |
| btt_skr_pro_v12 | BigTreeTech SKR PRO V1.2 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_pro_v12/btt_skr_pro_v12.yaml |
| btt_skr_v14 | BigTreeTech SKR V1.4 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skr_v14/btt_skr_v14.yaml |
| btt_skrat | BigTreeTech SKRat | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skrat/btt_skrat.yaml |
| esoterical_bigtreetech_skrat_v10_usb_can_bridge | BigTreeTech SKRat v1.0 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/bigtreetech/skrat_v10/esoterical_bigtreetech_skrat_v10_usb_can_bridge.yaml |
| esoterical_can_mainboard_bigtreetech_skrat_v10 | BigTreeTech SKRat v1.0 | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skrat_v10/esoterical_can_mainboard_bigtreetech_skrat_v10.yaml |
| esoterical_usb_mainboard_bigtreetech_skrat_v10 | BigTreeTech SKRat v1.0 USB | - | missing | ne | - | ne | profiles/mainboard/bigtreetech/skrat_v10/esoterical_usb_mainboard_bigtreetech_skrat_v10.yaml |
| custom_stm32h723_can | Generic STM32H723 USB-CAN Bridge Mainboard | dfu_util | missing | ano | katapult:usb, katapult:canbus | ne | profiles/mainboard/custom/stm32h723/custom_stm32h723_can.yaml |
| custom_stm32h723_usb | Custom STM32H723 USB Mainboard | dfu_util | missing | ano | - | ne | profiles/mainboard/custom/stm32h723/custom_stm32h723_usb.yaml |
| fysetc_aio_ii | FYSETC AIO II | - | missing | ne | - | ne | profiles/mainboard/fysetc/aio_ii/fysetc_aio_ii.yaml |
| fysetc_big_dipper | FYSETC Big Dipper | - | missing | ne | - | ne | profiles/mainboard/fysetc/big_dipper/fysetc_big_dipper.yaml |
| fysetc_catalyst_k | FYSETC CATALYST.K | - | missing | ne | - | ne | profiles/mainboard/fysetc/catalyst_k/fysetc_catalyst_k.yaml |
| fysetc_chameleon_x5 | FYSETC CHAMELEON X5 | - | missing | ne | - | ne | profiles/mainboard/fysetc/chameleon_x5/fysetc_chameleon_x5.yaml |
| fysetc_cheetah | FYSETC Cheetah | - | missing | ne | - | ne | profiles/mainboard/fysetc/cheetah/fysetc_cheetah.yaml |
| fysetc_cheetah_v20 | FYSETC Cheetah V2.0 | - | missing | ne | - | ne | profiles/mainboard/fysetc/cheetah_v20/fysetc_cheetah_v20.yaml |
| fysetc_cheetah_v30 | FYSETC Cheetah V3.0 | - | missing | ne | - | ne | profiles/mainboard/fysetc/cheetah_v30/fysetc_cheetah_v30.yaml |
| fysetc_e4 | FYSETC E4 | - | missing | ne | - | ne | profiles/mainboard/fysetc/e4/fysetc_e4.yaml |
| fysetc_f6_v13 | FYSETC F6 V1.3 | - | missing | ne | - | ne | profiles/mainboard/fysetc/f6_v13/fysetc_f6_v13.yaml |
| esoterical_fysetc_hexa_distro_fusion_usb_can_bridge | Fysetc Hexa Distro Fusion USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/fysetc/hexa_distro_fusion/esoterical_fysetc_hexa_distro_fusion_usb_can_bridge.yaml |
| fysetc_s6 | FYSETC S6 | - | missing | ne | - | ne | profiles/mainboard/fysetc/s6/fysetc_s6.yaml |
| fysetc_spider | FYSETC Spider | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider/fysetc_spider.yaml |
| esoterical_fysetc_spider_king_usb_can_bridge | Fysetc Spider King USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/fysetc/spider_king/esoterical_fysetc_spider_king_usb_can_bridge.yaml |
| fysetc_spider_king | FYSETC Spider King | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_king/fysetc_spider_king.yaml |
| esoterical_can_mainboard_fysetc_spider_pro | Fysetc Spider Pro | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_pro/esoterical_can_mainboard_fysetc_spider_pro.yaml |
| esoterical_fysetc_spider_pro_usb_can_bridge | Fysetc Spider Pro USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/fysetc/spider_pro/esoterical_fysetc_spider_pro_usb_can_bridge.yaml |
| esoterical_fysetc_spider_v10_usb_can_bridge | Fysetc Spider v1.0 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/fysetc/spider_v10/esoterical_fysetc_spider_v10_usb_can_bridge.yaml |
| esoterical_usb_mainboard_fysetc_spider_v10 | Fysetc Spider V1.0 USB | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_v10/esoterical_usb_mainboard_fysetc_spider_v10.yaml |
| esoterical_fysetc_spider_v2_2_usb_can_bridge | Fysetc Spider v2.2 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/fysetc/spider_v2_2/esoterical_fysetc_spider_v2_2_usb_can_bridge.yaml |
| esoterical_usb_mainboard_fysetc_spider_v2_2 | Fysetc Spider v2.2 USB | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_v2_2/esoterical_usb_mainboard_fysetc_spider_v2_2.yaml |
| esoterical_fysetc_spider_v2_3_usb_can_bridge | Fysetc Spider v2.3 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/fysetc/spider_v2_3/esoterical_fysetc_spider_v2_3_usb_can_bridge.yaml |
| esoterical_usb_mainboard_fysetc_spider_v2_3 | Fysetc Spider v2.3 USB | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_v2_3/esoterical_usb_mainboard_fysetc_spider_v2_3.yaml |
| esoterical_fysetc_spider_v30_usb_can_bridge | Fysetc Spider v3.0 USB-CAN bridge | dfu_util | generic | ano | katapult:usb, katapult:canbus | ano | profiles/mainboard/fysetc/spider_v30/esoterical_fysetc_spider_v30_usb_can_bridge.yaml |
| esoterical_usb_mainboard_fysetc_spider_v30 | Fysetc Spider v3.0 USB | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_v30/esoterical_usb_mainboard_fysetc_spider_v30.yaml |
| esoterical_usb_mainboard_fysetc_spider_v30_h7 | Fysetc Spider v3.0 H7 USB | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_v30_h7/esoterical_usb_mainboard_fysetc_spider_v30_h7.yaml |
| fysetc_spider_v3_h7 | FYSETC Spider V3 H7 | - | missing | ne | - | ne | profiles/mainboard/fysetc/spider_v3_h7/fysetc_spider_v3_h7.yaml |
| fysetc_stridemax_dual_fd_v2 | FYSETC StrideMax Dual FD V2 | - | missing | ne | - | ne | profiles/mainboard/fysetc/stridemax_dual_fd_v2/fysetc_stridemax_dual_fd_v2.yaml |
| isik_ouroboros_usb | Isik's Tech Ouroboros USB | klipper_make_flash_dfu | specific | ano | klipper:usb | ano | profiles/mainboard/isik_s_tech/ouroboros/isik_ouroboros_usb.yaml |
| esoterical_can_mainboard_ldo_leviathan_v1_2 | LDO Leviathan v1.2 | - | missing | ne | - | ne | profiles/mainboard/ldo/leviathan_v1_2/esoterical_can_mainboard_ldo_leviathan_v1_2.yaml |
| esoterical_usb_mainboard_ldo_leviathan_v1_2 | LDO Leviathan v1.2 USB | - | missing | ne | - | ne | profiles/mainboard/ldo/leviathan_v1_2/esoterical_usb_mainboard_ldo_leviathan_v1_2.yaml |
| esoterical_can_mainboard_ldo_leviathan_v1_3 | LDO Leviathan v1.3 | - | missing | ne | - | ne | profiles/mainboard/ldo/leviathan_v1_3/esoterical_can_mainboard_ldo_leviathan_v1_3.yaml |
| esoterical_usb_mainboard_ldo_leviathan_v1_3 | LDO Leviathan v1.3 USB | - | missing | ne | - | ne | profiles/mainboard/ldo/leviathan_v1_3/esoterical_usb_mainboard_ldo_leviathan_v1_3.yaml |
| mellow_fly_407zg_usb | Mellow Fly-407ZG USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_407zg/mellow_fly_407zg_usb.yaml |
| mellow_fly_cdy_v2_usb | Mellow Fly-CDY V2 USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_cdy_v2/mellow_fly_cdy_v2_usb.yaml |
| mellow_fly_cdy_v3_usb | Mellow Fly-CDY V3 USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_cdy_v3/mellow_fly_cdy_v3_usb.yaml |
| mellow_fly_d5_can | Mellow FLY-D5 CAN | dfu_util | missing | ano | katapult:canbus | ano | profiles/mainboard/mellow/fly_d5/mellow_fly_d5_can.yaml |
| mellow_fly_d5_usb | Mellow FLY-D5 USB | dfu_util | missing | ano | katapult:usb | ano | profiles/mainboard/mellow/fly_d5/mellow_fly_d5_usb.yaml |
| esoterical_can_mainboard_mellow_fly_d5p | Mellow FLY-D5P | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_d5p/esoterical_can_mainboard_mellow_fly_d5p.yaml |
| esoterical_usb_mainboard_mellow_fly_d5p | Mellow FLY-D5P USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_d5p/esoterical_usb_mainboard_mellow_fly_d5p.yaml |
| mellow_fly_dp5_can | Mellow FLY-DP5 CAN | dfu_util | missing | ano | katapult:canbus | ano | profiles/mainboard/mellow/fly_dp5/mellow_fly_dp5_can.yaml |
| mellow_fly_e3_v2_can | Mellow Fly-E3 V2 CAN | sdcard | missing | ne | - | ano | profiles/mainboard/mellow/fly_e3_v2/mellow_fly_e3_v2_can.yaml |
| mellow_fly_e3_v2_usb_can_bridge | Mellow Fly-E3 V2 USB-CAN bridge | sdcard | missing | ne | - | ano | profiles/mainboard/mellow/fly_e3_v2/mellow_fly_e3_v2_usb_can_bridge.yaml |
| mellow_fly_gemini_v2_usb | Mellow Fly-Gemini V2 USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_gemini_v2/mellow_fly_gemini_v2_usb.yaml |
| mellow_fly_gemini_v3_usb | Mellow Fly-Gemini V3 USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_gemini_v3/mellow_fly_gemini_v3_usb.yaml |
| esoterical_can_mainboard_mellow_fly_micro4 | Mellow FLY-Micro4 | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_micro4/esoterical_can_mainboard_mellow_fly_micro4.yaml |
| mellow_fly_rrf_e3_pro_v3_usb | Mellow FLY RRF E3 PRO V3 USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_rrf_e3_pro_v3/mellow_fly_rrf_e3_pro_v3_usb.yaml |
| esoterical_can_mainboard_mellow_fly_super8 | Mellow Fly-Super8 | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_super8/esoterical_can_mainboard_mellow_fly_super8.yaml |
| esoterical_usb_mainboard_mellow_fly_super8 | Mellow Fly-Super8 USB | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_super8/esoterical_usb_mainboard_mellow_fly_super8.yaml |
| mellow_fly_super8_can | Mellow Fly-Super8 CAN | sdcard | missing | ne | - | ano | profiles/mainboard/mellow/fly_super8/mellow_fly_super8_can.yaml |
| mellow_fly_super8_usb_can_bridge | Mellow Fly-Super8 USB-CAN bridge | sdcard | missing | ne | - | ano | profiles/mainboard/mellow/fly_super8/mellow_fly_super8_usb_can_bridge.yaml |
| esoterical_can_mainboard_mellow_fly_super8_pro_h723 | Mellow Fly-Super8 Pro H723 | - | missing | ne | - | ne | profiles/mainboard/mellow/fly_super8_pro_h723/esoterical_can_mainboard_mellow_fly_super8_pro_h723.yaml |
| mellow_fly_super8_pro_h723_usb_can_bridge | Mellow Fly-Super8 Pro H723 USB-CAN bridge | sdcard | specific | ne | - | ano | profiles/mainboard/mellow/fly_super8_pro_h723/mellow_fly_super8_pro_h723_usb_can_bridge.yaml |
| esoterical_can_mainboard_mks_monster8_v2 | MKS Monster8 v2 | - | missing | ne | - | ne | profiles/mainboard/mks/monster8_v2/esoterical_can_mainboard_mks_monster8_v2.yaml |
| esoterical_usb_mainboard_mks_monster8_v2 | MKS Monster8 v2 USB | - | missing | ne | - | ne | profiles/mainboard/mks/monster8_v2/esoterical_usb_mainboard_mks_monster8_v2.yaml |
| btt_ebb2240_2209_can | BigTreeTech EBB 2240/2209 CAN | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb2240_2209/btt_ebb2240_2209_can.yaml |
| btt_ebb36_can_catalog | BigTreeTech EBB 36 CAN | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb36/btt_ebb36_can_catalog.yaml |
| btt_ebb36_gen2_can | BigTreeTech EBB36 Gen2 | dfu_util | specific | ano | katapult:canbus | ano | profiles/toolhead/bigtreetech/ebb36_gen2/btt_ebb36_gen2_can.yaml |
| btt_ebb36_gen2_catalog | BigTreeTech EBB36 GEN2 V1.0 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb36_gen2/btt_ebb36_gen2_catalog.yaml |
| btt_ebb36_gen2_usb | BigTreeTech EBB36 Gen2 USB | dfu_util | specific | ano | katapult:usb | ano | profiles/toolhead/bigtreetech/ebb36_gen2/btt_ebb36_gen2_usb.yaml |
| btt_ebb36_v12_can | BigTreeTech EBB36 V1.2 | dfu_util | missing | ano | katapult:canbus | ano | profiles/toolhead/bigtreetech/ebb36_v12/btt_ebb36_v12_can.yaml |
| btt_ebb42_can_catalog | BigTreeTech EBB 42 CAN | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb42/btt_ebb42_can_catalog.yaml |
| btt_ebb42_gen2_can | BigTreeTech EBB42 Gen2 | dfu_util | specific | ano | katapult:canbus | ano | profiles/toolhead/bigtreetech/ebb42_gen2/btt_ebb42_gen2_can.yaml |
| btt_ebb42_gen2_catalog | BigTreeTech EBB42 GEN2 V1.0 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb42_gen2/btt_ebb42_gen2_catalog.yaml |
| btt_ebb42_gen2_usb | BigTreeTech EBB42 Gen2 USB | dfu_util | specific | ano | katapult:usb | ano | profiles/toolhead/bigtreetech/ebb42_gen2/btt_ebb42_gen2_usb.yaml |
| esoterical_can_toolhead_bigtreetech_ebb42_v1_2 | BigTreeTech EBB42 V1.2 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb42_v1_2/esoterical_can_toolhead_bigtreetech_ebb42_v1_2.yaml |
| btt_ebb_sb2209_can_rp2040 | BigTreeTech EBB SB2209 CAN RP2040 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb_sb2209_can_rp2040/btt_ebb_sb2209_can_rp2040.yaml |
| btt_ebb_sb2209_usb_v10 | BigTreeTech EBB SB2209 USB V1.0 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/ebb_sb2209_usb_v10/btt_ebb_sb2209_usb_v10.yaml |
| esoterical_usb_toolhead_bigtreetech_eddy | BigTreeTech Eddy USB | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/eddy/esoterical_usb_toolhead_bigtreetech_eddy.yaml |
| esoterical_can_toolhead_bigtreetech_eddy_duo | BigTreeTech Eddy Duo | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/eddy_duo/esoterical_can_toolhead_bigtreetech_eddy_duo.yaml |
| esoterical_usb_toolhead_bigtreetech_mmb | BigTreeTech MMB USB | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/mmb/esoterical_usb_toolhead_bigtreetech_mmb.yaml |
| btt_mmb_can_v10 | BigTreeTech MMB CAN V1.0 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/mmb_can_v10/btt_mmb_can_v10.yaml |
| btt_mmb_can_v20 | BigTreeTech MMB CAN V2.0 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/mmb_can_v20/btt_mmb_can_v20.yaml |
| esoterical_can_toolhead_bigtreetech_mmb_v10 | BigTreeTech MMB v1.0 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/mmb_v10/esoterical_can_toolhead_bigtreetech_mmb_v10.yaml |
| esoterical_can_toolhead_bigtreetech_mmb_v20 | BigTreeTech MMB v2.0 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/mmb_v20/esoterical_can_toolhead_bigtreetech_mmb_v20.yaml |
| btt_rodent | BigTreeTech Rodent | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/rodent/btt_rodent.yaml |
| esoterical_usb_toolhead_bigtreetech_sb2209_usb | BigTreeTech SB2209-USB | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/sb2209/esoterical_usb_toolhead_bigtreetech_sb2209_usb.yaml |
| esoterical_can_toolhead_bigtreetech_sb2209_and_sb2240 | BigTreeTech SB2209 and SB2240 | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/sb2209_and_sb2240/esoterical_can_toolhead_bigtreetech_sb2209_and_sb2240.yaml |
| esoterical_can_toolhead_bigtreetech_sb2209_rp2040 | BigTreeTech SB2209 (RP2040) | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/sb2209_rp2040/esoterical_can_toolhead_bigtreetech_sb2209_rp2040.yaml |
| btt_u2c | BigTreeTech U2C | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/u2c/btt_u2c.yaml |
| btt_vivid | BigTreeTech ViViD | - | missing | ne | - | ne | profiles/toolhead/bigtreetech/vivid/btt_vivid.yaml |
| esoterical_can_toolhead_afc_lite_for_boxturtle | AFC-Lite for Boxturtle | - | missing | ne | - | ne | profiles/toolhead/esoterical/afc_lite_for_boxturtle/esoterical_can_toolhead_afc_lite_for_boxturtle.yaml |
| esoterical_usb_toolhead_afc_lite_for_boxturtle | AFC-Lite for Boxturtle USB | - | missing | ne | - | ne | profiles/toolhead/esoterical/afc_lite_for_boxturtle/esoterical_usb_toolhead_afc_lite_for_boxturtle.yaml |
| esoterical_can_toolhead_afc_pro | AFC-Pro | - | missing | ne | - | ne | profiles/toolhead/esoterical/afc_pro/esoterical_can_toolhead_afc_pro.yaml |
| esoterical_can_toolhead_dragondinghy | DragonDinghy | - | missing | ne | - | ne | profiles/toolhead/esoterical/dragondinghy/esoterical_can_toolhead_dragondinghy.yaml |
| esoterical_usb_toolhead_dragondinghy | DragonDinghy USB | - | missing | ne | - | ne | profiles/toolhead/esoterical/dragondinghy/esoterical_usb_toolhead_dragondinghy.yaml |
| fysetc_catalyst_k_toolhead | FYSETC Catalyst.K ToolHead | - | missing | ne | - | ne | profiles/toolhead/fysetc/catalyst_k_toolhead/fysetc_catalyst_k_toolhead.yaml |
| fysetc_erb_v10_usb | FYSETC ERB V1.0 USB | rp2040_bootsel_make_flash | specific | ano | klipper:usb | ano | profiles/toolhead/fysetc/erb_v10/fysetc_erb_v10_usb.yaml |
| fysetc_erb_v20_can | FYSETC ERB V2.0 CAN | rp2040_bootsel_make_flash | missing | ano | - | ne | profiles/toolhead/fysetc/erb_v20/fysetc_erb_v20_can.yaml |
| fysetc_erb_v20_usb | FYSETC ERB V2.0 USB | rp2040_bootsel_make_flash | specific | ano | katapult:usb | ano | profiles/toolhead/fysetc/erb_v20/fysetc_erb_v20_usb.yaml |
| esoterical_usb_toolhead_fysetc_h36 | Fysetc H36 USB | - | missing | ne | - | ne | profiles/toolhead/fysetc/h36/esoterical_usb_toolhead_fysetc_h36.yaml |
| fysetc_h36_combo | FYSETC H36 Combo | - | missing | ne | - | ne | profiles/toolhead/fysetc/h36_combo/fysetc_h36_combo.yaml |
| fysetc_h36_combo_v2 | FYSETC H36 Combo V2 | - | missing | ne | - | ne | profiles/toolhead/fysetc/h36_combo_v2/fysetc_h36_combo_v2.yaml |
| esoterical_usb_toolhead_fysetc_h36_v2 | Fysetc H36 V2 USB | - | missing | ne | - | ne | profiles/toolhead/fysetc/h36_v2/esoterical_usb_toolhead_fysetc_h36_v2.yaml |
| esoterical_can_toolhead_fysetc_h36_v20 | Fysetc H36 v2.0 | - | missing | ne | - | ne | profiles/toolhead/fysetc/h36_v20/esoterical_can_toolhead_fysetc_h36_v20.yaml |
| fysetc_hexa_distro_fusion | FYSETC Hexa Distro Fusion | - | missing | ne | - | ne | profiles/toolhead/fysetc/hexa_distro_fusion/fysetc_hexa_distro_fusion.yaml |
| fysetc_m36_hub_v1 | FYSETC M36 HUB V1 | - | missing | ne | - | ne | profiles/toolhead/fysetc/m36_hub_v1/fysetc_m36_hub_v1.yaml |
| esoterical_can_toolhead_fysetc_pitb_v10 | Fysetc PITB V1.0 | - | missing | ne | - | ne | profiles/toolhead/fysetc/pitb_v10/esoterical_can_toolhead_fysetc_pitb_v10.yaml |
| esoterical_usb_toolhead_fysetc_pitb_v10 | Fysetc PITB V1.0 USB | - | missing | ne | - | ne | profiles/toolhead/fysetc/pitb_v10/esoterical_usb_toolhead_fysetc_pitb_v10.yaml |
| esoterical_can_toolhead_fysetc_pitb_v20 | Fysetc PITB V2.0 | - | missing | ne | - | ne | profiles/toolhead/fysetc/pitb_v20/esoterical_can_toolhead_fysetc_pitb_v20.yaml |
| esoterical_usb_toolhead_fysetc_pitb_v20 | Fysetc PITB V2.0 USB | - | missing | ne | - | ne | profiles/toolhead/fysetc/pitb_v20/esoterical_usb_toolhead_fysetc_pitb_v20.yaml |
| fysetc_sb_can_toolhead | FYSETC SB CAN ToolHead | - | missing | ne | - | ne | profiles/toolhead/fysetc/sb_can_toolhead/fysetc_sb_can_toolhead.yaml |
| esoterical_usb_toolhead_fysetc_sb_combo_v2 | Fysetc SB Combo V2 USB | - | missing | ne | - | ne | profiles/toolhead/fysetc/sb_combo_v2/esoterical_usb_toolhead_fysetc_sb_combo_v2.yaml |
| fysetc_sb_combo_v2 | FYSETC SB Combo V2 | - | missing | ne | - | ne | profiles/toolhead/fysetc/sb_combo_v2/fysetc_sb_combo_v2.yaml |
| fysetc_ucan | FYSETC UCAN | - | missing | ne | - | ne | profiles/toolhead/fysetc/ucan/fysetc_ucan.yaml |
| esoterical_usb_toolhead_ldo_nitehawk36 | LDO Nitehawk36 USB | - | missing | ne | - | ne | profiles/toolhead/ldo/nitehawk36/esoterical_usb_toolhead_ldo_nitehawk36.yaml |
| esoterical_usb_toolhead_ldo_nitehawk_sb | LDO Nitehawk SB USB | - | missing | ne | - | ne | profiles/toolhead/ldo/nitehawk_sb/esoterical_usb_toolhead_ldo_nitehawk_sb.yaml |
| esoterical_can_toolhead_mellow_fly_ercf | Mellow Fly ERCF | - | missing | ne | - | ne | profiles/toolhead/mellow/fly_ercf/esoterical_can_toolhead_mellow_fly_ercf.yaml |
| mellow_fly_sb2040_v1_can | Mellow Fly-SB2040 V1 CAN | rp2040_bootsel_make_flash | missing | ano | katapult:canbus | ano | profiles/toolhead/mellow/fly_sb2040_v1/mellow_fly_sb2040_v1_can.yaml |
| mellow_fly_sb2040_v2_can | Mellow Fly-SB2040 V2 CAN | rp2040_bootsel_make_flash | missing | ano | katapult:canbus | ano | profiles/toolhead/mellow/fly_sb2040_v2/mellow_fly_sb2040_v2_can.yaml |
| mellow_fly_sb2040_v2_usb | Mellow Fly-SB2040 V2 USB | rp2040_bootsel_make_flash | missing | ano | katapult:usb | ano | profiles/toolhead/mellow/fly_sb2040_v2/mellow_fly_sb2040_v2_usb.yaml |
| esoterical_can_toolhead_mellow_fly_sb2040v1_v2 | Mellow Fly SB2040v1/v2 | - | missing | ne | - | ne | profiles/toolhead/mellow/fly_sb2040v1_v2/esoterical_can_toolhead_mellow_fly_sb2040v1_v2.yaml |
| esoterical_can_toolhead_mellow_fly_sb2040v3 | Mellow Fly SB2040v3 | - | missing | ne | - | ne | profiles/toolhead/mellow/fly_sb2040v3/esoterical_can_toolhead_mellow_fly_sb2040v3.yaml |
| mellow_fly_sht36_can | Mellow Fly-SHT36 CAN | dfu_util | missing | ano | katapult:canbus | ano | profiles/toolhead/mellow/fly_sht36/mellow_fly_sht36_can.yaml |
| esoterical_can_toolhead_mellow_fly_sht36_and_sht42 | Mellow Fly SHT36 and SHT42 | - | missing | ne | - | ne | profiles/toolhead/mellow/fly_sht36_and_sht42/esoterical_can_toolhead_mellow_fly_sht36_and_sht42.yaml |
| mellow_fly_sht36_v2_gd32f103_can | Mellow Fly-SHT36 V2 CAN GD32F103 | dfu_util | missing | ano | katapult:canbus | ne | profiles/toolhead/mellow/fly_sht36_v2_gd32f103/mellow_fly_sht36_v2_gd32f103_can.yaml |
| mellow_fly_sht36_v2_stm32f072_can | Mellow Fly-SHT36 V2 CAN STM32/APM32F072 | dfu_util | missing | ano | katapult:canbus | ano | profiles/toolhead/mellow/fly_sht36_v2_stm32f072/mellow_fly_sht36_v2_stm32f072_can.yaml |
| esoterical_can_toolhead_mellow_fly_sht36v2 | Mellow Fly SHT36v2 | - | missing | ne | - | ne | profiles/toolhead/mellow/fly_sht36v2/esoterical_can_toolhead_mellow_fly_sht36v2.yaml |
| esoterical_can_toolhead_mellow_fly_sht36v3 | Mellow Fly SHT36v3 | - | missing | ne | - | ne | profiles/toolhead/mellow/fly_sht36v3/esoterical_can_toolhead_mellow_fly_sht36v3.yaml |
| mellow_fly_sht42_can | Mellow Fly-SHT42 CAN | dfu_util | missing | ano | katapult:canbus | ano | profiles/toolhead/mellow/fly_sht42/mellow_fly_sht42_can.yaml |
| esoterical_can_toolhead_mks_thr36_v10 | MKS THR36 V1.0 | - | missing | ne | - | ne | profiles/toolhead/mks/thr36_v10/esoterical_can_toolhead_mks_thr36_v10.yaml |

## Všechny varianty EZFlash

Pouze přítomnost položek, nikoliv převzaté instrukce. Párování s lokálními profily a správnost údajů vyžadují ruční potvrzení dle výrobce.

| Varianta v EZFlash | Procesor | Boot ROM postup | Krok po bootloaderu |
|---|---|---|---|
| Mainboards / BigTreeTech / Kraken / Kraken | STM32H723 | ano | ne |
| Mainboards / BigTreeTech / Manta E3EZ / Manta E3EZ | stm32g0b1 | ano | ne |
| Mainboards / BigTreeTech / Experimental Manta M4P / Manta M4P | stm32g0b1 | ano | ano |
| Mainboards / BigTreeTech / Manta M5P / Manta M5P v1.0 | stm32g0b1 | ano | ne |
| Mainboards / BigTreeTech / Manta M8P / Manta M8P v1.1 | stm32g0b1 | ano | ne |
| Mainboards / BigTreeTech / Manta M8P / Manta M8P v2.0 | STM32H723 | ano | ne |
| Mainboards / BigTreeTech / Octopus / Octopus with F446 | STM32F446 | ano | ano |
| Mainboards / BigTreeTech / Octopus / Octopus with F429 | STM32F429 | ano | ano |
| Mainboards / BigTreeTech / Octopus / Octopus with F407 | STM32F407 | ano | ano |
| Mainboards / BigTreeTech / Octopus / Octopus with H723 | STM32H723 | ano | ano |
| Mainboards / BigTreeTech / Octopus / Octopus X7 (Troodon) | STM32F407 | ano | ne |
| Mainboards / BigTreeTech / Octopus Max EZ / Octopus Max EZ | STM32H723 | ano | ne |
| Mainboards / BigTreeTech / Octopus Pro / Octopus Pro v1.1 | STM32H723 | ano | ano |
| Mainboards / BigTreeTech / SKR Mini E3 / SKR Mini E3 v3.0 | stm32g0b1 | ano | ne |
| Mainboards / BigTreeTech / SKR Pico / SKR Pico | rp2040 | ano | ano |
| Mainboards / BigTreeTech / SKR-3 / SKR-3 | STM32H723 | ano | ne |
| Mainboards / BigTreeTech / SKR-3 / SKR-3 EZ with H723 | STM32H723 | ano | ne |
| Mainboards / BigTreeTech / SKR-3 / SKR-3 EZ with H743 | STM32H743 | ano | ne |
| Mainboards / BigTreeTech / SKRat / SKRat v1.0 | stm32g0b1 | ano | ne |
| Mainboards / Fysetc / Spider King / Spider King v1.0 | STM32F407 | ano | ne |
| Mainboards / Fysetc / Spider Pro / Spider Pro v1.0 | STM32H723 | ano | ne |
| Mainboards / Fysetc / Spider / Spider v1.0 | STM32F446 | ano | ano |
| Mainboards / Fysetc / Spider / Spider v2.2 | STM32F446 | ano | ano |
| Mainboards / Fysetc / Spider / Spider v2.3 | STM32F446 | ano | ano |
| Mainboards / Fysetc / Spider / Spider v3.0 | STM32F446 | ano | ne |
| Mainboards / Fysetc / Spider / Spider v3.0 with H723 | STM32H723 | ano | ne |
| Mainboards / Isik's Tech / Ouroboros / Ouroboros | STM32H723 | ano | ne |
| Mainboards / LDO / Leviathan / Leviathan v1.2 | STM32F446 | ano | ne |
| Mainboards / LDO / Leviathan / Leviathan v1.3 | STM32H743 | ano | ne |
| Mainboards / LDO / Positron Mainboard / Positron Mainboard | rp2040 | ano | ne |
| Mainboards / MKS / Monster8 / Monster8 v2 | STM32F407 | ano | ne |
| Mainboards / Mellow / FLY-DP5 / FLY-DP5 | STM32F072 | ano | ne |
| Mainboards / Mellow / FLY Micro4 / FLY Micro4 | rp2040 | ano | ne |
| Mainboards / Mellow / FLY Super8 / FLY Super8 | STM32F407 | ano | ano |
| Mainboards / Mellow / FLY Super8 / FLY Super8 Pro | STM32H723 | ano | ano |
| MMU Boards / BigTreeTech / MMB CAN / MMB CAN v1.0 and V1.1 | stm32g0b1 | ano | ano |
| MMU Boards / BigTreeTech / MMB CAN / MMB CAN v2.0 | stm32g0b1 | ano | ne |
| MMU Boards / Fysetc / Chameleon X5 / Chameleon X5 | STM32F407 | ano | ne |
| MMU Boards / Isik's Tech / AFC-Lite for Boxturtle / AFC-Lite for Boxturtle | STM32H723 | ano | ne |
| MMU Boards / Isik's Tech / AFC Pro / AFC Pro | STM32H723 | ano | ne |
| MMU Boards / Mellow / FLY ERCF / FLY ERCF v1.0 | rp2040 | ano | ano |
| MMU Boards / Mellow / FLY ERCF / FLY ERCF v2.0 | rp2040 | ano | ano |
| MMU Boards / Mellow / FLY MMU / FLY MMU | STM32H723 | ano | ne |
| Toolheads / BigTreeTech / EBB36 / EBB36 v1.2 | stm32g0b1 | ano | ne |
| Toolheads / BigTreeTech / EBB36 / EBB36 Gen2 v1.0 | stm32g0b1 | ano | ne |
| Toolheads / BigTreeTech / EBB42 / EBB42 v1.2 | stm32g0b1 | ano | ne |
| Toolheads / BigTreeTech / EBB42 / EBB42 Gen2 v1.0 | stm32g0b1 | ano | ne |
| Toolheads / BigTreeTech / SB2209 / SB2209 | stm32g0b1 | ano | ano |
| Toolheads / BigTreeTech / SB2209 / SB2209 (RP2040) | rp2040 | ano | ano |
| Toolheads / BigTreeTech / SB2209 / SB2209-USB | rp2040 | ano | ne |
| Toolheads / BigTreeTech / SB2240 / SB2240 | stm32g0b1 | ano | ano |
| Toolheads / Fysetc / SB Combo / SB Combo v2 | stm32F072 | ano | ne |
| Toolheads / Fysetc / SB-CAN-TH / SB-CAN-TH | stm32F072 | ano | ne |
| Toolheads / Fysetc / H36 / H36 | stm32g0b1 | ano | ne |
| Toolheads / MKS / THR36 / THR36 v1.0 | rp2040 | ano | ne |
| Toolheads / LDO / Nitehawk-SB / Nitehawk-SB | rp2040 | ano | ne |
| Toolheads / LDO / Nitehawk-SB / Nitehawk-SB v2 | stm32g0b1 | ano | ne |
| Toolheads / LDO / Nitehawk36 / Nitehawk36 | rp2040 | ano | ne |
| Toolheads / LDO / Picobilical / Picobilical | rp2040 | ano | ne |
| Toolheads / LDO / Positron Toolhead PCB / Positron PV3 Toolhead | rp2040 | ano | ne |
| Toolheads / OrbiterProjects / Orbitool O2 / Orbitool O2 | stm32f042 | ano | ne |
| Toolheads / OrbiterProjects / Orbitool O2S / Orbitool O2S | stm32f072 | ano | ne |
| Toolheads / OrbiterProjects / Orbitool SO3 / Orbitool SO3 | stm32f042 | ano | ne |
| Toolheads / Mellow / SB2040 / SB2040 v1 | rp2040 | ano | ne |
| Toolheads / Mellow / SB2040 / SB2040 v2 | rp2040 | ano | ne |
| Toolheads / Mellow / SB2040 / SB2040 v3 | rp2040 | ano | ano |
| Toolheads / Mellow / SHT36 / SHT36 v1 | stm32F072 | ano | ano |
| Toolheads / Mellow / SHT36 / SHT36 v2 with F702 | stm32F072 | ano | ano |
| Toolheads / Mellow / SHT36 / SHT36 v2 with F103 | STM32F103 | ano | ano |
| Toolheads / Mellow / SHT36 / SHT36 v3 | rp2040 | ano | ano |
| Toolheads / Mellow / SHT36 / SHT36 Pro | rp2040 | ano | ano |
| Toolheads / Mellow / SHT42 / SHT42 | stm32F072 | ano | ano |
| Toolheads / Mellow / TOOL-LITE / TOOL-LITE-CAN | rp2040 | ano | ne |
| Toolheads / Mellow / TOOL-LITE / TOOL-LITE-232 | rp2040 | ano | ne |
| Input Shaper Boards / Fysetc / Portable Input Shaper / Portable Input Shaper | rp2040 | ano | ne |
| Input Shaper Boards / Isik's Tech / KUBSA / KUSBA v2.4 | rp2040 | ano | ne |
| Input Shaper Boards / Isik's Tech / KUBSA / KUSBA Pro v1.0 LIS2DW | STM32F042 | ano | ne |
| Input Shaper Boards / Isik's Tech / KUBSA / KUSBA Pro v2.0 ADXL345 | STM32G431 | ano | ne |
| Input Shaper Boards / LDO / Rethonance Hub / Rethonance Hub v1.0 | stm32g0b1 | ano | ne |
| Input Shaper Boards / Mellow / Fly ADXL345 / Fly ADXL345 | rp2040 | ano | ne |
| Input Shaper Boards / Mellow / Fly LIS2DW / Fly LIS2DW | rp2040 | ano | ne |
| Input Shaper Boards / Provok3d / Nozzle ADXL / Nozzle ADXL v1 | STM32F072 | ano | ne |
| Other Boards / 3DAixperts / Skirt Button PCB / Skirt Button PCB | STM32F072 | ano | ne |
| Other Boards / BigTreeTech / Eddy / Eddy USB | rp2040 | ano | ne |
| Other Boards / BigTreeTech / Eddy / Eddy Duo | rp2040 | ano | ano |
| Other Boards / BigTreeTech / MMB Cubic / MMB Cubic v1.0 | stm32g0b1 | ano | ne |
| Other Boards / BigTreeTech / HBB / HBB | rp2040 | ano | ne |
| Other Boards / Fysetc / Hexa Distro Fusion / Hexa Distro Fusion | STM32F072 | ano | ne |
| Other Boards / Fysetc / PITB / PITB v1.0 | rp2040 | ano | ne |
| Other Boards / Fysetc / PITB / PITB v2.0 | rp2040 | ano | ne |
| Other Boards / Isik's Tech / Birds Nest Boards / Birds Nest CAN | stm32g0b1 | ano | ne |
| Other Boards / Isik's Tech / Birds Nest Boards / Birds Nest USB | stm32g0b1 | ano | ne |
| Other Boards / Isik's Tech / Hedeghog Klipper IO Board / Hedeghog Klipper IO Board | stm32g0b1 | ano | ne |
| Other Boards / Isik's Tech / Nevermore PCBs / Nevermore Max 2 PCB | stm32g0b1 | ano | ne |
| Other Boards / Isik's Tech / Nevermore PCBs / Nevermore Mini and Stealthmax PCB | stm32g0b1 | ano | ne |
| Other Boards / Isik's Tech / Nevermore PCBs / Nevermore Stealthmax PCB 2 | stm32g0b1 | ano | ne |
| Other Boards / LDO / Amplify Standalone / Amplify Standalone | STM32F042 | ano | ne |
| Other Boards / Provok3d / Therm^2 / Therm^2 | STM32F042 | ano | ne |
| Other Boards / Replimat Labs / DragonDinghy / DragonDinghy | STM32F072 | ano | ne |
| Other Boards / Triangle-Lab / PUP board / PUP board | rp2040 | ano | ne |
| Other Boards / Vano3dla / Single Lane Board for EMU / Single Lane Board for EMU | stm32g0b1 | ano | ano |
| Other Boards / Voron Design / Klipper Expander / Klipper Expander | STM32F042 | ano | ano |
| Other Boards / Voron Design / V0 Display / V0 Display | STM32F042 | ano | ano |
| Other Boards / Voron Design / V0 Display / V0 Micro Display | STM32F042 | ano | ano |
| Other Boards / Voron Design / V0 Display / V0 Display RP2040 | rp2040 | ano | ne |

## Prioritní zjištění

1. Opravit fallback YAML parser a přidat test načítání seznamových položek obsahujících VID:PID. Dotčeno všech 23 profilů označených `generic`.
2. Doplnit ověřené vstupní kroky pro 23 obecných a 14 chybějících profilů, které katalog označuje supports_dfu; u generických vlastních profilů nelze předpokládat konkrétní tlačítka.
3. Oddělit kroky před a po flashování do samostatných fází se záchytem stavu a potvrzením uživatele.
4. Rozlišit STM32 DFU, RP2040 BOOTSEL a instalaci ze SD; neoznačovat vše jako STM32 DFU.
5. Ověřit jednotlivě nabízené cíle, zejména Katapult CAN pro mainboard používaný jako jediný USB-CAN bridge; po restartu bridge nemusí být CAN síť k dispozici.
6. Manuálně prověřit soulad každé revize s primární dokumentací, bootloader offsety, komunikačními piny a napájením; tento strukturální audit to neověřuje.

