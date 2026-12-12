return {
    name = "Red Tally",

    inspect = function(c)
        if c.charges == 0 then
            return "A dry red line across the mouthpiece. The space for a name is bare. No uses left."
        end

        local detail, request
        if c.state % 2 == 0 then
            detail = "One red nick for a nameless death. Odd Sanity adds a second nick."
            request = c.sanity % 2 == 1 and "+2" or "-1"
        else
            detail = "Two red nicks, close as front teeth. Even Sanity rubs one away."
            request = c.sanity % 2 == 0 and "+2" or "-1"
        end
        local uses = c.charges == 1 and "Last use." or c.charges .. " uses left."
        return detail .. " " .. uses .. " Spend one action to request " .. request .. " Sanity."
    end,

    apply = function(c)
        local text, pair, delta = "The line is dry.", c.state, 0
        if c.charges > 0 then
            if c.sanity % 2 == c.state % 2 then
                delta = -1
                text = "The tally holds. You taste the penny that ought to lie under a tongue."
            elseif c.state % 2 == 0 then
                pair, delta = 1, 2
                text = "A second nick fits against the first. Your lip rests in the narrow space between."
            else
                pair, delta = 0, 2
                text = "You rub out one of the two marks. A little warmth stays on your thumb."
            end
        end
        return {text = text, state = pair, sanity_delta = delta}
    end
}
