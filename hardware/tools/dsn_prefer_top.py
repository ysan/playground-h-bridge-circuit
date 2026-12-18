# Freerouting に渡す DSN に、「裏 (B.Cu) の層はなるべく使わない」という重みを書き足す
# 裏は GND のベタにしているので、裏に信号の線が通ると、ベタが切れて GND の帰り道が遠回りになるため
# 使い方: python3 dsn_prefer_top.py <入力.dsn> <出力.dsn>
import sys
SETTINGS = '''    (autoroute_settings
      (fanout off)
      (autoroute on)
      (postroute on)
      (vias on)
      (via_costs 200)
      (plane_via_costs 5)
      (start_ripup_costs 100)
      (start_pass_no 1)
      (layer_rule F.Cu
        (active on)
        (preferred_direction horizontal)
        (preferred_direction_trace_costs 1.0)
        (against_preferred_direction_trace_costs 1.2)
      )
      (layer_rule B.Cu
        (active on)
        (preferred_direction vertical)
        (preferred_direction_trace_costs 6.0)
        (against_preferred_direction_trace_costs 8.0)
      )
    )
'''
s = open(sys.argv[1]).read()
key = '    (via "Via[0-1]_800:400_um")\n    (rule'
assert s.count(key) == 1
s = s.replace(key, SETTINGS + key)
open(sys.argv[2], "w").write(s)
