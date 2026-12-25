define stops
  set $s = $arg0
  set $n = 0
  while $s != 0
    printf "%s %d\n", $s->name, $s->minutes
    set $s = $s->next
    set $n = $n + 1
  end
  printf "%d stops\n", $n
end
