"use client"

import * as React from "react"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"

/** An icon button that explains itself on hover and focus, and to screen readers. */
function TipButton({
  label,
  side = "bottom",
  className,
  ...props
}: React.ComponentProps<typeof Button> & {
  label: string
  side?: "top" | "bottom" | "left" | "right"
}) {
  return (
    <Tooltip>
      <TooltipTrigger render={<Button
            aria-label={label}
            className={cn("rounded-full transition-colors duration-200 ease-out hover:bg-foreground/10 dark:hover:bg-foreground/10", className)}
            {...props}
          />} />
      <TooltipContent side={side}>{label}</TooltipContent>
    </Tooltip>
  )
}

export { TipButton }
