# TEMPLATE: доступ к веб-интерфейсу AdGuard Home через адрес роутера только из LAN.
# Замените <ROUTER_LAN_IP> и <ADGUARD_VETH_CONTAINER_IP>.

/ip firewall nat add chain=dstnat action=dst-nat \
  to-addresses="<ADGUARD_VETH_CONTAINER_IP>" to-ports=3000 \
  protocol=tcp in-interface-list=LAN dst-address="<ROUTER_LAN_IP>" dst-port=3000 \
  comment="AdGuardHome web UI"
