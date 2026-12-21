-- Follow old prints. On a fresh return to one of them, cut straight to the player.
return function(c)
    local h = c.history
    local n = #h
    local point = h[n-3] or h[1]
    local now, prev = h[n], h[n-1]
    if prev and (now.x ~= prev.x or now.y ~= prev.y) then
        for i = 1, n-2 do
            if h[i].x == now.x and h[i].y == now.y then point = now end
        end
    end
    local dx, dy = 0, 0
    if point.x > c.mx then dx = 1 elseif point.x < c.mx then dx = -1 end
    if point.y > c.my then dy = 1 elseif point.y < c.my then dy = -1 end
    return {dx=dx, dy=dy, state=c.state}
end
