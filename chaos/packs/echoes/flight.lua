return {
    name = "Loose End",

    inspect = function(c)
        if c.charges == 0 then
            return "A single pawprint. The trail goes no further. No uses left."
        end
        local first = c.charges == 3
        local detail = first and "A pawprint ends in midair. Mark Sanity " .. c.sanity .. ". Stay there and it catches you."
            or "It hunts your last mark, Sanity " .. c.state .. ". Elsewhere you can breathe."
        local delta = first and "+1" or (c.sanity == c.state and "-2" or "+2")
        local uses = c.charges == 1 and "Last use." or c.charges .. " uses left."
        return detail .. " " .. uses .. " Spend one action to request " .. delta .. " Sanity."
    end,

    apply = function(c)
        if c.charges == 3 then
            return {text = "You breathe in. Four paws fall silent.", state = c.sanity, sanity_delta = 1}
        elseif c.charges > 0 then
            local caught = c.sanity == c.state
            return {text = caught and "Hot breath at the back of your knee." or "You hear only your own breath.",
                    state = c.sanity, sanity_delta = caught and -2 or 2}
        end
        return {text = "No breath comes.", state = c.state, sanity_delta = 0}
    end
}
