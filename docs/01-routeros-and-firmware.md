# RouterOS и железо

## Устройство

- Модель: **MikroTik L009UiGS-2HaxD** (RouterBOARD, архитектура `arm`).
- RouterOS: **7.25.3**, канал обновлений `stable`, пакеты `routeros`, `wifi-qcom`, `container` версии 7.25.3.
- RouterBOARD firmware: обновлена с 7.25.1 до **7.25.3**.
- Накопитель: USB-диск ~128 ГБ, файловая система ext4, смонтирован как `/usb1-part1`.
  Используется для root-dir контейнеров и слоёв образов.
- Внутренняя flash: 128 МБ; на момент настройки свободно ~83 МБ — данные AdGuard Home вынесены на USB.
- Оперативная память: 512 МБ; mihomo занимает ~140 МБ, AdGuard Home ~56 МБ.
  CPU load часто высокий из-за mihomo; при добавлении сервисов это нужно учитывать.
- Serial number, MAC-адреса, публичный WAN-IP и LAN-адреса в документацию не включены.

## Проверка версий и обновлений

```routeros
/system resource print
/system package print
/system package update check-for-updates
/system package update print
/system routerboard print
```

Обновление прошивки RouterBOARD:

```routeros
/system routerboard upgrade
/system reboot
```

После перезагрузки проверка:

```routeros
/system routerboard print
# current-firmware и upgrade-firmware должны совпадать с версией RouterOS
```

**Грабли:** обновление RouterOS и RouterBOARD firmware — разные операции. После
`/system routerboard upgrade` обязательно нужна перезагрузка, иначе `current-firmware`
останется старой.

## Контейнеры RouterOS

- Пакет `container` установлен; контейнеры работают в `arm`.
- Root-dir контейнеров — на USB: `/usb1-part1/Containers/<имя>`.
- Для контейнеров созданы отдельные veth-интерфейсы, адреса и маршруты описаны в документации
  соответствующих сервисов.
- `/container/add` в RouterOS 7.25.3 **не принимает** параметры `arch`/`os` — архитектура
  выбирается автоматически из манифеста образа.
- **Грабли:** `root-dir` должен отсутствовать до `/container/add`, иначе ошибка
  `root-dir ... already exists`. Каталоги для монтирования (`conf`/`work`) создаются отдельно
  от `root-dir`.

## Полезные команды

```routeros
/container print brief
/container print detail
/container/envs print detail where list="MihomoProxyRoS"
/interface veth print detail
/ip address print
/ip route print detail
```

## Скрипты и планировщики на момент настройки

| Имя | Назначение | Источник |
|---|---|---|
| `IP_MihomoProxyRoS` | загрузка IP/ASN/geoip списков в address-list | установщик mihomo-proxy-ros |
| `FWD_update` | загрузка DNS FWD-записей для прокси-доменов (`MihomoProxyRoS`) | установщик mihomo-proxy-ros |
| `FWD_update_RU` | загрузка DNS FWD-записей российских доменов (`Yandex`) | установщик mihomo-proxy-ros |
| `route_UP` | поднятие маршрутов `MihomoProxyRoS0`/`MihomoProxyRoS1` | установщик mihomo-proxy-ros |
| `adguard-failover` | проверка AdGuard и переключение DNS на резервный DoH | добавлен в рамках доработок |

| Планировщик | Интервал | Действие |
|---|---|---|
| `update_FWD` | 1 день, 06:30 | запуск `FWD_update`, `FWD_update_RU`, `IP_MihomoProxyRoS` |
| `route_UP` | 10 секунд | запуск `route_UP` |
| `adguard-failover` | 15 секунд, `start-time=startup` | запуск `adguard-failover` |

Старый скрипт `dns-failover` и его планировщик удалены с роутера после перехода на AdGuard Home;
исходник сохранён в [scripts/archive/dns-failover.rsc](../scripts/archive/dns-failover.rsc).
