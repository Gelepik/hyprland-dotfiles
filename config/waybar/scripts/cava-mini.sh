#!/bin/bash
# Маленький эквалайзер (4 столбика)

cava -p ~/.config/cava/waybar | while IFS=';' read -ra bars; do
    n=${#bars[@]}
    [ "$n" -lt 1 ] && continue
    output=""
    for k in 0 1 2 3; do
        i=$(( k * (n - 1) / 3 ))
        case ${bars[$i]} in
            0) output+="▁" ;;
            1) output+="▂" ;;
            2) output+="▃" ;;
            3) output+="▄" ;;
            4) output+="▅" ;;
            5) output+="▆" ;;
            6) output+="▇" ;;
            *) output+="█" ;;
        esac
    done
    printf '%s\n' "$output"
done
