return {
    name = "Hound's Heel",

    inspect = function(c)
        if c.charges == 0 then
            return "The two tracks end at the lip of the whistle. No uses left."
        end

        local detail, request
        if c.charges == 3 then
            detail = "A paw doubles back inside a heelprint. Mark Sanity " .. c.sanity ..
                     ". Second use asks +2 at or below it, -1 above."
            request = "-1"
        elseif c.sanity <= c.state then
            detail = "At or below the trail mark of " .. c.state ..
                     " Sanity. One thumb covers both prints."
            request = "+2"
        else
            detail = "Above the trail mark of " .. c.state ..
                     " Sanity. Four claw tips show beyond the heel."
            request = "-1"
        end
        local uses = c.charges == 1 and "Last use." or c.charges .. " uses left."
        return detail .. " " .. uses .. " Spend one action to request " .. request .. " Sanity."
    end,

    apply = function(c)
        local text, mark, delta = "The brass is smooth.", c.state, 0
        if c.charges == 3 then
            mark, delta = c.sanity, -1
            text = "You blow. A heel taps in the brass. Four small nails tap their way back."
        elseif c.charges > 0 then
            if c.sanity <= mark then
                delta = 2
                text = c.charges == 1
                    and "Your thumb fills the heel. The brass cools from the toes back."
                    or "You press the two tracks into one. For once the echo stops when you do."
            else
                delta = -1
                text = "You lift your thumb. The last tap lands on the soft part underneath."
            end
        end
        return {text = text, state = mark, sanity_delta = delta}
    end
}
