return {
    name = "Afterbell",

    inspect = function(c)
        local detail, request
        if c.charges == 0 then
            return "The little bell is cold against the tin. No uses left."
        elseif c.charges == 3 then
            detail = "A bell the size of a seed. Inside it, the thin note of the plain whistle you heard."
            request = "+2"
        elseif c.charges == 2 and c.insight == 0 then
            detail = "At zero Insight, pinch the bell still."
            request = "-1"
        elseif c.charges == 2 then
            detail = "With Insight, let the bell ring twice."
            request = "+1"
        elseif c.state == 2 then
            detail = "Two notes lie against each other like the blades of closed shears."
            request = "-2"
        else
            detail = "A warm dent in the tin. One soft note fits it exactly."
            request = "+2"
        end
        local uses = c.charges == 1 and "Last use." or c.charges .. " uses left."
        return detail .. " " .. uses .. " Spend one action to request " .. request .. " Sanity."
    end,

    apply = function(c)
        local text, tone, delta = "The tin is cold.", c.state, 0
        if c.charges == 3 then
            tone, delta = 1, 2
            text = "One clear note. You feel its round edge go on turning under your nail."
        elseif c.charges == 2 then
            if c.insight == 0 then
                tone, delta = 0, -1
                text = "You pinch the bell quiet. For a breath the ringing is all in your teeth."
            else
                tone, delta = 2, 1
                text = "A second note slips under the first. A hair's breadth of warm tin divides them."
            end
        elseif c.charges == 1 then
            tone = 0
            if c.state == 2 then
                delta = -2
                text = "The notes slide shut. For a moment your breath seems to end on either side of them."
            else
                delta = 2
                text = "The last note settles in the dent. You feel the tin come level under your finger."
            end
        end
        return {text = text, state = tone, sanity_delta = delta}
    end
}
