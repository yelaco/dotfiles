-- Equal-height horizontal rows for the portrait display.
-- Native layout targets retain normal Hyprland gaps, borders and grouping.
hl.layout.register("equal-rows", {
    recalculate = function(ctx)
        local count = #ctx.targets
        if count == 0 then return end
        for index, target in ipairs(ctx.targets) do
            target:place(ctx:row(index, count))
        end
    end,
})
