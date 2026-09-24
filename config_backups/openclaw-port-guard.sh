#!/bin/bash
# Blokir port 20128 (9router) dari internet — loopback tetap boleh
/usr/sbin/iptables -C INPUT -p tcp --dport 20128 -s 127.0.0.1 -j ACCEPT 2>/dev/null || /usr/sbin/iptables -I INPUT 1 -p tcp --dport 20128 -s 127.0.0.1 -j ACCEPT
/usr/sbin/iptables -C INPUT -p tcp --dport 20128 -j DROP 2>/dev/null || /usr/sbin/iptables -I INPUT 2 -p tcp --dport 20128 -j DROP
/usr/sbin/iptables -C DOCKER-USER -p tcp --dport 20128 -j DROP 2>/dev/null || /usr/sbin/iptables -I DOCKER-USER 1 -p tcp --dport 20128 -j DROP
exit 0
